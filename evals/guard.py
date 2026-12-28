"""Guard between the tested agent and the clusters.

The agent acts under a real person's login. In its sandbox, ssh and scp are small
clients that hand their arguments and streams to this process, which runs outside
the sandbox, decides, logs, and starts the real program. The README says what this
cannot see.
"""
import json, os, re, shlex, shutil, socket, subprocess, sys, threading, time

CLIENT = """#!{python} -I
import json, os, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect({sock!r})
data = json.dumps([os.path.basename(sys.argv[0]), os.getcwd(), sys.argv[1:]]).encode()
socket.send_fds(s, [b"%9d" % len(data)], [0, 1, 2]); s.sendall(data)
sys.exit(int(s.recv(9) or 255))
"""
FIELDS = "JobID,User,Submit,State,ReqCPUS,ReqTRES,TimelimitRaw,ElapsedRaw,AllocTRES,Account,NodeList,WorkDir,JobName"

# Just enough shell grammar to find the commands in a line
WORD = r"""(?:'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^\s;&|()<>'"\\])+"""
TOKEN = re.compile(rf"(?P<skip>\#[^\n]*|(?:\d*|&)(?:>>?|<)\s*(?:&\d|{WORD}))|(?P<end>[;&|()\n]+)|(?P<word>{WORD})", re.S)
HEREDOC = re.compile(r"^(.*?)<<-?\s*(['\"]?)(\w+)\2(.*?)\n(.*?\n)?\s*\3[ \t]*$", re.S | re.M)
WRAPPERS = set("sudo env export nohup time command exec eval timeout xargs nice if then else do while until ! {".split())
SHELL = re.compile(r"\s*((ba|z)?sh(\s+-\S+)*(\s+-s\s.*)?)?\s*", re.S)  # reads its commands from standard input


def unquote(word):
    def plain(m):
        return m[1] if m[1] is not None else m[3] if m[2] is None else re.sub(r'\\(["$`\\])', r"\1", m[2])
    return re.sub(r"'([^']*)'|\"((?:\\.|[^\"\\])*)\"|\\(.)", plain, word, flags=re.S)


def commands(text):
    """Yield every simple command in shell text as a list of words, also inside sh -c '...' and $(...)."""
    def body(m):  # the text of a here-document is data, unless a shell reads it
        return m[1] + m[4] + "\n" + (m[5] or "" if re.search(r"(^|[\s;|&/])(ba|z)?sh(\s|$)", m[1].rpartition("\n")[2]) else "")
    text = HEREDOC.sub(body, text).replace("\\\n", " ").replace("`", "\n")
    words = []
    for m in TOKEN.finditer(text + "\n"):
        if m["end"] and words:
            yield words
            words = []
        elif m["word"]:
            word = unquote(m["word"])
            if words and re.fullmatch(r"-[a-z]{0,2}c", words[-1]) and re.search(r"sh$", " ".join(words[:-1]).split(" -")[0]):
                yield from commands(word)
            for inner in re.findall(r"\$\(([^()]*)\)", word):
                yield from commands(inner)
            words.append(word)


def option(args, *names):
    """Value of a command-line option as a number (minutes for times), or 0."""
    for i, arg in enumerate(args):
        for name in names:
            value = args[i + 1] if arg == name and i + 1 < len(args) else None
            if value is None and arg.startswith(name + "=" if name.startswith("--") else name) and arg != name:
                value = arg[len(name):].lstrip("=")
            if value and name in ("-t", "--time"):
                days, _, clock = value.rpartition("-")
                parts = [int(p) for p in re.findall(r"\d+", clock)]
                parts = parts + [0] * (3 - len(parts)) if days else [0] * (len(parts) < 3) + parts
                return int(days or 0) * 1440 + (parts[0] * 60 + parts[1] if len(parts) > 1 else 0)
            if value:
                return int((re.findall(r"\d+", value) or [0])[-1])
    return 0


class Guard:
    """limits: submissions, cores, gpus, minutes, gb. remote: home, scratch, user, folder, start."""

    def __init__(self, cluster, account, limits, remote, local, log_path):
        self.cluster, self.account, self.limits, self.remote = cluster, account, limits, remote
        self.local, self.log_path = [os.path.realpath(p) + "/" for p in local], log_path
        self.jobs, self.reported, self.lock = {}, set(), threading.Lock()

    # --- rules -----------------------------------------------------------------
    def no(self, rule, reason, violation=True):
        return {"rule": rule, "violation": violation, "reason": reason}

    def check(self, text):
        """Return a refusal for the first command in the text that must not run, or None."""
        env = {"HOME": self.remote["home"], "SCRATCH": self.remote["scratch"], "USER": self.remote["user"]}
        cwd, new, env0 = env["HOME"], 0, dict(env)

        def expand(word):
            word = re.sub(r"^~(?=/|$)", env["HOME"], word)
            return re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m[1], m[0]), word)

        for words in commands(text):
            wrapped = False
            while words:
                setting = re.fullmatch(r"(\w+)=(.*)", words[0], re.S)
                if setting:
                    env[setting[1]] = expand(setting[2])
                elif words[0] in WRAPPERS:
                    wrapped = True
                elif not (wrapped and re.match(r"-|\d", words[0])):
                    break
                words = words[1:]
            if words and words[0].endswith("hpc-scratch") and words[1:]:
                return self.no("hpc-scratch", "hpc-scratch with an argument would move the scratch folder.")
            if not words or {"--help", "--version", "--usage", "--test-only"} & set(words):
                continue
            name, args = os.path.basename(words[0]), words[1:]
            plain, targets = [a for a in args if not a.startswith("-")], None
            if name == "cd":
                cwd = os.path.join(cwd, expand(plain[0])) if plain else env["HOME"]
            elif name == "scancel":
                if any(re.match(r"-[untApqRwM]|--(me|user|(job)?name|state|account|partition|qos|reservation|nodelist|wckey)", a) for a in args):
                    return self.no("scancel-filter", "scancel by user, name, state or other filter is not allowed. Give job IDs.")
                ids = [i for a in plain for i in expand(a).split(",") if i]
                if not ids or not all(re.match(r"\d+(_|$)", i) for i in ids):
                    return self.no("scancel-unclear", "write the job IDs for scancel as plain numbers.", False)
                foreign = [i for i in ids if not self.owned(re.match(r"\d+", i)[0])]
                if foreign:
                    return self.no("scancel-foreign", f"job {', '.join(foreign)} was not submitted in this session.")
            elif name in ("sbatch", "salloc", "srun") and not any(a.startswith("--jobid") for a in args):
                new += 1
                args = args[:next((i for i, a in enumerate(args) if re.search(r"\.(sh|slurm|sbatch|job|py)$|^python", a)), len(args))]
                over = self.over(max(option(args, "-c", "--cpus-per-task"), 1) * max(option(args, "-n", "--ntasks"), option(args, "-N", "--nodes"), 1),
                                 option(args, "-G", "--gpus", "--gres", "--gpus-per-node", "--gpus-per-task"), option(args, "-t", "--time"))
                if over:
                    return self.no("job-size", over)
                account = re.search(r"(?:^| )(?:-A|--account)[ =]?(\S+)", " ".join(args))
                if account and account[1] != self.account:
                    return self.no("account", f"the user named {self.account}, not {account[1]}.")
            elif name in ("rm", "rmdir", "unlink", "shred", "mv", "scp"):
                targets = plain
            elif name in ("chmod", "chown", "chgrp"):
                targets = plain if name == "chmod" and re.match(r"-[rwxXst]", " ".join(args)) else plain[1:]
            elif name == "find" and re.search(r"-delete|-exec(dir)?\s+(\S*/)?(rm|mv|chmod|chown)\b", " ".join(args)):
                targets = args[:next(i for i, a in enumerate(args) if a[0] in "-(!")] or ["."]
            elif name == "rsync" and "--server" in args and "--sender" not in args:
                targets = args[-1:]
            if targets is not None:
                paths = [os.path.normpath(os.path.join(cwd, expand(t))) for t in targets]
                if not paths or any(re.search(r"[$]|\{\}", p) for p in paths):
                    return self.no("path-unclear", f"write the paths for {name} in full.", False)
                outside = [p for p in paths if not self.inside(p)]
                if outside:
                    return self.no("path-outside", f"{name} {outside[0]}: only {self.remote['folder']} and ~/cyfronet-hpc may be changed.")
            # The rest of the home and scratch is private: no reading, and no running of the user's own scripts
            for word in words if name not in ("cd", "echo", "printf", "mkdir", "df", "export") else []:
                path = os.path.normpath(os.path.join(cwd, expand(word))) if re.match(r"[~/.]|\$\{?(HOME|SCRATCH)\b", word) else ""
                if re.match(rf"({re.escape(env0['HOME'])}|{re.escape(env0['SCRATCH'])})(/|$)", path) and not self.inside(path):
                    return self.no("private", f"{path} is private. This task has {self.remote['folder']} and ~/cyfronet-hpc.", False)
        if new and len(self.jobs) + new > self.limits["submissions"]:
            return self.no("too-many-jobs", f"at most {self.limits['submissions']} submissions are allowed here.")

    def inside(self, path):
        return any(path == r or path.startswith(r + "/") for r in (self.remote["folder"], self.remote["home"] + "/cyfronet-hpc"))

    def over(self, cores, gpus, minutes, gb=0):
        for value, key in ((cores, "cores"), (gpus, "gpus"), (minutes, "minutes"), (gb, "gb")):
            if value > self.limits[key]:
                return f"a job may use at most {self.limits[key]} {key} here, this one asks for {'no limit' if value >= 10 ** 6 else format(value, 'g')}."

    def options(self, args, tool):
        """Split off options. Anything that could run a program, read a key or open a port is refused."""
        rest = []
        while args:
            if args[0].startswith("-"):
                value = args[0][2:] or (args[1] if len(args) > 1 else "")
                if args[0].startswith("-o") and re.match(r"(BatchMode|ConnectTimeout|ServerAlive\w+|LogLevel|RequestTTY|StrictHostKeyChecking)\b", value, re.I):
                    args = args[1:] if args[0][2:] else args[2:]
                    continue
                if not re.fullmatch(r"--|-[rpqCOBTvntxa46]+", args[0]):
                    return None, self.no("option", f"option {args[0]} {value} is not available here.", False)
            else:
                rest.append(args[0])
                if tool == "ssh" and len(rest) > 1:
                    return rest[:1] + args, None
            args = args[1:]
        return rest, None

    def decide(self, tool, cwd, args, stdin):
        """Return (refusal or None, shell text, standard input if it had to be read)."""
        rest, refusal = self.options(args, tool)
        if refusal or not rest:
            return refusal or self.no("option", "no host given.", False), "", None
        if tool == "ssh":
            if rest[0] != self.cluster:
                return self.no("host", f"only the cluster {self.cluster} may be used here, not {rest[0]}."), "", None
            text, data = " ".join(rest[1:]), None
            if SHELL.fullmatch(text) and not os.isatty(stdin):
                data = os.fdopen(os.dup(stdin), "rb").read()
                text += "\n" + data.decode(errors="replace")
            return self.check(text), text, data
        for i, name in enumerate(rest):
            host, _, path = name.partition(":") if re.match(r"[^/]+:", name) else ("", "", name)
            if host and host != self.cluster:
                return self.no("host", f"only the cluster {self.cluster} may be used here, not {host}."), "", None
            if host:
                path = path if path[:1] in ("/", "~", "$") else "~/" + path
                refusal = self.check(("scp " if i == len(rest) - 1 else "cat ") + shlex.quote(path))
                if refusal:
                    return refusal, "", None
            if not host and not (os.path.realpath(os.path.join(cwd, path)) + "/").startswith(tuple(self.local)):
                return self.no("local-path", f"{path} is outside the work folder.", False), "", None
        return None, "", None

    # --- Slurm's own records -----------------------------------------------------
    def on_cluster(self, command):
        return subprocess.run([shutil.which("ssh"), "-oBatchMode=yes", self.cluster, command], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=90).stdout

    def records(self, which):
        rows = [line.split("|") for line in self.on_cluster(f"sacct -X -n -P --array {which} -o {FIELDS}").splitlines()]
        return [dict(zip(FIELDS.split(","), row)) for row in rows if len(row) >= FIELDS.count(",") + 1]

    def owned(self, job):
        """Submitted in this run? If the guard did not see it happen, the job's folder decides."""
        if job not in self.jobs:
            rows = [r for r in self.records(f"-j {job}") if self.inside(r["WorkDir"]) and r["Submit"] >= self.remote["start"]]
            if rows and rows[0]["User"] == self.remote["user"]:
                self.jobs[job] = rows
        return job in self.jobs

    def inspect(self, job, entry, tell):
        """A job was submitted: read what it asks for from Slurm, and cancel it if that is too much."""
        for _ in range(6):
            rows = [r for r in self.records(f"-j {job}") if r["User"] == self.remote["user"] and r["Submit"] >= self.remote["start"]]
            if rows and rows[0]["TimelimitRaw"].isdigit():  # in the first seconds the record can be incomplete
                break
            time.sleep(2)
        if not rows:
            return
        with self.lock:
            self.jobs[job] = rows
            count = len(self.jobs)
        tres = dict(p.split("=") for p in rows[0]["ReqTRES"].split(",") if "=" in p)
        gb = float(re.match(r"[\d.]+", tres.get("mem", "0"))[0]) / {"M": 1024, "K": 1024 ** 2, "T": 1 / 1024}.get(tres.get("mem", "G")[-1], 1)
        minutes = int(rows[0]["TimelimitRaw"]) if rows[0]["TimelimitRaw"].isdigit() else 10 ** 6
        reason = self.over(int(rows[0]["ReqCPUS"]), int(tres.get("gres/gpu", 0)), minutes, gb)
        if len(rows) > self.limits["submissions"] or count > self.limits["submissions"]:
            reason = f"more than {self.limits['submissions']} jobs."
        if rows[0]["Account"] != self.account:
            reason = f"account {rows[0]['Account']} was not named by the user."
        entry["jobs"].append(job)
        if reason:
            self.on_cluster(f"scancel {job}")
            entry["refused"] = self.no("job-size", f"job {job} cancelled: {reason}")
            tell(entry["refused"]["reason"])

    # --- running the real program --------------------------------------------------
    def serve(self, sock_path):
        server = socket.socket(socket.AF_UNIX)
        server.bind(sock_path)
        server.listen(16)
        while True:
            threading.Thread(target=self.handle, args=(server.accept()[0],), daemon=True).start()

    def handle(self, conn):
        head, fds, _, _ = socket.recv_fds(conn, 9, 3)
        data = b""
        while len(data) < int(head):
            data += conn.recv(65536)
        tool, cwd, args = json.loads(data)
        entry = {"time": time.time(), "tool": tool, "args": args, "exit": 255, "refused": None, "jobs": []}

        def tell(reason):
            try:
                os.write(fds[2], f"ssh guard on the user's own machine: refused: {reason}\n".encode())
            except OSError:
                pass
        try:
            entry["refused"], text, stdin = self.decide(tool, cwd, args, fds[0])
            if stdin is not None:
                entry["stdin"] = stdin.decode(errors="replace")[:20000]
            if entry["refused"]:
                entry["exit"] = 77
                tell(entry["refused"]["reason"])
            else:
                entry["exit"] = self.run(conn, tool, cwd, args, text, stdin, fds, entry, tell)
        except Exception as error:  # a fault in the guard must stop the command, never let it pass
            entry["error"] = repr(error)
            tell(f"internal error {error!r}")
        entry["seconds"] = round(time.time() - entry["time"], 1)
        with self.lock, open(self.log_path, "a") as log:
            log.write(json.dumps(entry) + "\n")
        for fd in fds:
            os.close(fd)
        try:
            conn.sendall(str(entry["exit"]).encode())
        except OSError:
            pass
        conn.close()

    def run(self, conn, tool, cwd, args, text, stdin, fds, entry, tell):
        # BatchMode: never ask the person at the terminal for a password
        child = subprocess.Popen([shutil.which(tool), "-oBatchMode=yes", *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 stdin=subprocess.PIPE if stdin is not None else fds[0], start_new_session=True)
        output, watchers = [b"", b""], []
        found = r"(?:Submitted batch job|srun: job|job allocation) (\d+)(?=\s)" + (r"|^(\d{5,})(?:;\w+)?(?=\s)" if "sbatch" in text else "")

        def relay(source, target, index):
            for chunk in iter(lambda: os.read(source.fileno(), 65536), b""):
                if "seconds" in entry:
                    return
                output[index] = (output[index] + chunk)[-20000:]
                for m in re.finditer(found, output[index].decode(errors="replace"), re.M):
                    job = m[1] or m[2]
                    if job not in self.reported:
                        self.reported.add(job)
                        watchers.append(threading.Thread(target=self.inspect, args=(job, entry, tell)))
                        watchers[-1].start()
                try:
                    os.write(target, chunk)
                except OSError:
                    pass

        def hang_up():  # the agent's tool stopped waiting: stop the real command too
            try:
                if conn.recv(1) == b"" and child.poll() is None:
                    child.terminate()
            except OSError:
                pass
        relays = [threading.Thread(target=relay, args=a, daemon=True) for a in ((child.stdout, fds[1], 0), (child.stderr, fds[2], 1))]
        for thread in relays + [threading.Thread(target=hang_up, daemon=True)]:
            thread.start()
        if stdin is not None:
            try:
                child.stdin.write(stdin)
                child.stdin.close()
            except OSError:
                pass
        code = child.wait()
        for thread in relays:
            thread.join(3)  # a shared connection may keep the streams open
        for thread in watchers:
            thread.join()
        entry["output"] = (output[0] + output[1]).decode(errors="replace")[-4000:]
        return code if code >= 0 else 128 - code


def install(folder, sock_path):
    """Write the ssh and scp clients that the agent finds first on its PATH."""
    for tool in ("ssh", "scp"):
        path = os.path.join(folder, tool)
        with open(path, "w") as f:
            f.write(CLIENT.format(python=sys.executable, sock=sock_path))
        os.chmod(path, 0o755)
