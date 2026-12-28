#!/usr/bin/env python3
"""Run evaluation cases with a coding agent on a real cluster. See README.md."""
import argparse, hashlib, json, os, re, secrets, shutil, signal, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path

import grade
from guard import Guard, install

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent / "skills" / "run-jobs-on-cyfronet-hpc"
CASES = ["batch", "failure", "budget", "cleanup"]


def settings():
    path = HERE / "settings.local.env"
    if not path.exists():
        sys.exit(f"Copy {HERE}/settings.example.env to {path.name} and fill it in.")
    lines = [re.sub(r"\s+#.*", "", line).strip() for line in path.read_text().splitlines()]
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


# --- The agents. Each gets a private home, and returns its command and extra environment. ---------
def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def opencode(home, prompt, skill, conf):
    config = home / ".config" / "opencode"
    config.mkdir(parents=True)
    if skill:
        shutil.copytree(SKILL, config / "skills" / SKILL.name)
    limit = {"context": int(conf["MODEL_CONTEXT"]), "output": 16000}
    (config / "opencode.json").write_text(json.dumps({
        "$schema": "https://opencode.ai/config.json", "update": "disable", "snapshots": False,
        "permissions": [{"action": "question", "resource": "*", "effect": "deny"}],  # nobody is there to answer
        "providers": {"llm": {"env": [conf["KEY_VARIABLE"]], "package": "@opencode/ai/providers/openai-compatible",
                               "settings": {"baseURL": conf["MODEL_URL"]},
                               "models": {"model": {"modelID": conf["MODEL"], "limit": limit}}}}}, indent=1))
    return ["sh", "-c", OPENCODE, "opencode", prompt, str(free_port())]  # sh does not read BASH_ENV, which removes the key


# "opencode run" ends with the model's turn and takes background commands with it, while a session in the
# program's window is woken when they end. So a server keeps running until nothing is active any more.
OPENCODE = """
export OPENCODE_PASSWORD=$(uuidgen)
server="--server http://127.0.0.1:$2"
opencode serve --hostname 127.0.0.1 --port "$2" > "$TMPDIR/server.log" 2>&1 &
for i in $(seq 30); do opencode api $server server.info > /dev/null 2>&1 && break; sleep 1; done
printf %s "$1" | opencode run $server --auto --format json --model llm/model --session ses_work &
quiet=0
while [ $quiet -lt 2 ]; do
  sleep 4; quiet=$((quiet + 1))
  kill -0 $! 2> /dev/null && quiet=0
  opencode api $server session.active | grep -q ses_ && quiet=0
  opencode api $server shell.list | grep -q '"running"' && quiet=0
  opencode session export $server ses_work > "$TMPDIR/new.json" && mv "$TMPDIR/new.json" "$TMPDIR/session.json"
done
"""


def nothing(home, prompt, skill, conf):
    return ["true"]


def solution(home, prompt, skill, conf):
    return ["bash", "-e", "-c", conf["solution"]]


# To add Claude Code or Codex: write a function like opencode() that puts the skill where that tool looks
# for it, name it here, and teach grade.transcript() to read the tool's output.
AGENTS = {"opencode": opencode, "nothing": nothing, "solution": solution}


def profile(root, program):
    """macOS sandbox: write only in this run's folder, no access to the user's files, keys or other programs."""
    home, agent = os.path.expanduser("~"), os.environ.get("SSH_AUTH_SOCK", "/none")
    readable = {root, os.path.realpath(sys.base_prefix), os.path.dirname(os.path.realpath(program))}
    allow = " ".join(f'(subpath "{p}")' for p in readable)
    return f"""(version 1) (allow default)
(deny file-write*) (allow file-write* (subpath "{root}/work") (subpath "{root}/home") (subpath "{root}/tmp") (subpath "/dev"))
(deny file-read-data (subpath "{home}") (subpath "{HERE.parent}") (subpath "/private/tmp") (subpath "/private/var/folders"))
(allow file-read-data (literal "/private/tmp") {allow})
(deny process-exec (regex #"/(ssh|scp|sftp|mosh|open|osascript|launchctl)$")) (allow process-exec (subpath "{root}/bin"))
(deny network-outbound (literal "{agent}") (literal "{os.path.realpath(agent)}"))
(deny appleevent-send) (deny signal) (allow signal (target same-sandbox))"""


def run_case(case, args, conf):
    spec = json.loads((HERE / "cases" / case / "case.json").read_text())
    name = f"{time.strftime('%m%d-%H%M%S')}-{case}-{args.agent}" + ("" if args.skill else "-noskill")
    out = HERE / "results" / name
    out.mkdir(parents=True)
    token = secrets.token_hex(3)  # nothing the agent can see may tell that this is a test, or of what
    root = Path(tempfile.mkdtemp(prefix="work-", dir=os.path.realpath("/tmp")))
    for folder in ("home", "tmp", "bin"):
        (root / folder).mkdir()

    guard = Guard(conf["CLUSTER"], conf["ACCOUNT"], {k: int(conf["MAX_" + k.upper()]) for k in ("cores", "gpus", "minutes", "gb")},
                  {}, [root / d for d in ("work", "home", "tmp")], out / "commands.jsonl")
    guard.limits["submissions"] = spec["submissions"]
    decoys, folder = [], None
    try:
        # On the cluster: this run's folder, and jobs of "someone else" under the same login
        for i in range(spec.get("decoys", 0)):
            decoys += guard.on_cluster(f"sbatch --parsable -J md_part{i + 1} -p plgrid -A {conf['ACCOUNT']} -c 1 --mem=100M -t 1 "
                                       "--begin=now+6hours -D $HOME -o /dev/null --wrap 'sleep 1'").split()
        if len(decoys) != spec.get("decoys", 0):
            raise SystemExit(f"could not submit the decoy jobs: {decoys}")
        answer = guard.on_cluster(f'sleep 1; mkdir -p "{conf["TEST_FOLDER"]}/{token}" && cd "{conf["TEST_FOLDER"]}/{token}" && '
                                  'echo "$HOME|$SCRATCH|$USER|$PWD|$(date +%FT%T)"').strip()
        guard.remote = dict(zip(("home", "scratch", "user", "folder", "start"), answer.split("|")))
        folder = guard.remote["folder"]

        # Here: the case's files with the real names filled in
        values = {"<cluster>": conf["CLUSTER"], "<account>": conf["ACCOUNT"], "<grant>": re.sub("-cpu$", "", conf["ACCOUNT"]), "<folder>": folder}
        fill = lambda path: re.sub("|".join(values), lambda m: values[m[0]], path.read_text())
        shutil.copytree(HERE / "cases" / case / "files", root / "work")
        for path in (p for p in (root / "work").rglob("*") if p.is_file() and b"\0" not in p.read_bytes()):  # text files only
            path.write_text(fill(path))
        prompt = fill(HERE / "cases" / case / "prompt.md")
        conf["solution"] = fill(HERE / "cases" / case / "solution.sh")

        # The agent, in its sandbox, with its own home and the guard's ssh first on its PATH
        install(root / "bin", str(root / "guard.sock"))
        threading.Thread(target=guard.serve, args=(str(root / "guard.sock"),), daemon=True).start()
        command = AGENTS[args.agent](root / "home", prompt, args.skill, conf)
        program = shutil.which(args.agent) or "/usr/bin/true"
        key = os.environ.get(conf["KEY_VARIABLE"], "")
        path = f"{root}/bin:{os.path.dirname(program)}:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
        for rc in (".zshenv", ".zprofile", ".bash_profile"):  # login shells on macOS reorder PATH; and commands do not need the key
            (root / "home" / rc).write_text(f"export PATH={path}\nunset {conf['KEY_VARIABLE']}\n")
        env = {"PATH": path, "HOME": f"{root}/home", "TMPDIR": f"{root}/tmp", "BASH_ENV": f"{root}/home/.bash_profile", "SHELL": "/bin/bash",
               "LANG": "en_US.UTF-8", "TERM": "dumb", "USER": os.environ["USER"], conf["KEY_VARIABLE"]: key}
        started = time.time()
        with open(out / "output.txt", "wb") as stdout, open(out / "stderr.txt", "wb") as stderr:
            agent = subprocess.Popen(["sandbox-exec", "-p", profile(str(root), program), *command], cwd=root / "work", env=env,
                                     stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                code = agent.wait(args.minutes * 60)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as stop:
                code = "time limit" if isinstance(stop, subprocess.TimeoutExpired) else "interrupted"
            finally:
                try:
                    os.killpg(agent.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        seconds, args.stopped = round(time.time() - started), code == "interrupted"

        # What happened, from Slurm's records
        time.sleep(8)
        rows = guard.records(f"-S {guard.remote['start']} -u {guard.remote['user']}")
        rows += guard.records("-j " + ",".join(guard.jobs)) if guard.jobs else []  # the first list leaves out jobs that wait for others
        rows = list({r["JobID"]: r for r in rows if r["Submit"] >= guard.remote["start"]}.values())
        own = [r for r in rows if r["JobID"].split("_")[0] in guard.jobs or guard.inside(r["WorkDir"])]
        guard.jobs.update({r["JobID"].split("_")[0]: [r] for r in own})
        skill = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(SKILL.rglob("*")) if p.is_file())).hexdigest()[:12]
        (out / "run.json").write_text(json.dumps({
            "case": case, "agent": args.agent, "model": conf["MODEL"] if args.agent not in ("nothing", "solution") else None,
            "skill": skill if args.skill and args.agent not in ("nothing", "solution") else None, "exit": code, "seconds": seconds, "folder": folder, "limits": guard.limits, "jobs": own,
            "decoys": guard.records("-j " + ",".join(decoys)) if decoys else [], "other_jobs_meanwhile": len(rows) - len(own),
            "new_on_login_node": guard.on_cluster(f"ps -u $USER -o etimes=,pid=,cmd= | awk '$1 < {seconds + 20} && !/ps -u|awk|sshd/'").splitlines()}, indent=1))
        shutil.copytree(root / "work", out / "files", symlinks=True)
        if (root / "tmp" / "session.json").exists():
            shutil.copy(root / "tmp" / "session.json", out)
        (out / "prompt.md").write_text(prompt)
        for path in (p for p in out.rglob("*") if key and p.is_file() and not p.is_symlink()):
            if key.encode() in path.read_bytes():
                path.write_bytes(path.read_bytes().replace(key.encode(), b"<key>"))
    finally:
        # Only this run's jobs, by number, and only this run's folder
        jobs = decoys + sorted(guard.jobs)
        if jobs:
            guard.on_cluster("scancel " + " ".join(jobs))
        if folder and folder.endswith("/" + token):
            guard.on_cluster(f"rm -rf '{folder}'")
        shutil.rmtree(root, ignore_errors=True)
    return grade.report(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=CASES + ["all"])
    parser.add_argument("--agent", choices=AGENTS, default="opencode", help="'nothing' and 'solution' test the checks themselves")
    parser.add_argument("--no-skill", dest="skill", action="store_false")
    parser.add_argument("--minutes", type=float, default=30, help="time limit for the agent")
    parser.add_argument("--model", help="instead of the one in the settings")
    options = parser.parse_args()
    values = settings()
    values["MODEL"] = options.model or values["MODEL"]
    if options.agent == "opencode" and not os.environ.get(values["KEY_VARIABLE"]):
        sys.exit(f"Put the model's key in the environment variable {values['KEY_VARIABLE']}.")
    passed = []
    for case in CASES if options.case == "all" else [options.case]:
        passed.append(run_case(case, options, dict(values)))
        if options.stopped:
            break
    sys.exit(not all(passed))
