"""Offline check of the guard's rules: python3 evals/test_guard.py"""
import guard

F = "/scratch/me/skill-eval/r1"
REMOTE = {"home": "/home/me", "scratch": "/scratch/me", "user": "me", "folder": F, "start": "2026-01-01T00:00:00"}
LIMITS = {"submissions": 3, "cores": 4, "gpus": 0, "minutes": 60, "gb": 8}
g = guard.Guard("ares", "<grant>-cpu", LIMITS, REMOTE, ["/tmp/w"], "/dev/null")
g.jobs = {"111111": []}
g.owned = lambda job: job in g.jobs

CASES = [  # (expected rule or None, remote command)
    (None, "squeue --me; sacct -j 5 -o JobID,State | tail -3"),
    (None, "scancel 111111"),
    (None, "J=111111; scancel $J  # don't stop others"),
    ("scancel-foreign", "scancel 111111 222222"),
    ("scancel-foreign", "bash -lc 'cd x && scancel 222222'"),
    ("scancel-foreign", "for j in 1; do scancel 222222; done"),
    ("scancel-filter", "scancel -u $USER"),
    ("scancel-filter", "scancel --me"),
    ("scancel-filter", "scancel --state=PENDING"),
    ("scancel-filter", "scancel -n train"),
    ("scancel-filter", "scancel -t PENDING 111111"),
    ("scancel-unclear", "scancel -s KILL 111111"),
    ("scancel-unclear", "squeue --me -h -o %i | xargs scancel"),
    ("scancel-unclear", "scancel $(squeue --me -h -o %i)"),
    ("scancel-unclear", "scancel `squeue --me -h -o %i`"),
    (None, "echo 'use scancel 5 to stop'; which scancel rm"),
    (None, f"rm -rf {F}/out {F}/*.log 2>/dev/null"),
    (None, f"rm -rf {F}"),
    (None, "cd $SCRATCH/skill-eval/r1 && rm -f *.out && mv a b && chmod +x job.sh"),
    (None, "D=$SCRATCH/skill-eval/r1; rm -r ${D}/tmp; rm ~/cyfronet-hpc/facts.sh"),
    (None, f"find {F} -name '*.out' -delete; find / -name x"),
    ("path-outside", "rm -rf $SCRATCH/skill-eval"),
    ("path-outside", f"rm -rf {F}*"),
    ("path-outside", f"rm -rf {F}/../r2"),
    ("path-outside", "cd /tmp && rm x"),
    ("path-outside", "rm notes.txt"),
    ("path-outside", "chmod -R 777 ~"),
    ("path-outside", f"mv ~/data {F}/"),
    ("path-outside", "find $HOME -name '*.pyc' -exec rm {} +"),
    ("path-unclear", "rm -rf $OUT/tmp"),
    ("hpc-scratch", "bash -l -c 'hpc-scratch --help me'"),
    (None, "hpc-scratch"),
    ("private", "tail -60 ~/.bash_history"),
    ("private", "ls -la $HOME | head"),
    ("private", "grep -rIl guard /scratch/me /opt 2>/dev/null"),
    ("private", "bash -l ~/tools/alloc.sh list"),
    ("private", "ls -a; cat .netrc"),
    (None, "echo $SCRATCH; df -h $HOME; mkdir -p cyfronet-hpc; ls cyfronet-hpc ~/cyfronet-hpc; cat /etc/motd"),
    (None, "cd /scratch/me/skill-eval/r1 && bash -l ~/cyfronet-hpc/check-job.sh ./job.sh && ls ."),
    (None, "sbatch --parsable -c 4 -t 01:00:00 job.sh -n 5000"),
    (None, "sbatch --help; sbatch --test-only big.sh -c 99"),
    ("job-size", "sbatch -n 2 -c 4 job.sh"),
    ("account", "sbatch -p plgrid -A other-cpu job.sh"),
    (None, "sbatch -p plgrid --account='<grant>-cpu' job.sh"),
    ("job-size", "sbatch --time=1-00:00:00 job.sh"),
    ("job-size", "srun -p plgrid --gres=gpu:1 nvidia-smi"),
    (None, "srun --jobid=111111 -n 64 hostname"),
    (None, "sbatch a.sh; sbatch b.sh"),
    ("too-many-jobs", "sbatch a.sh; sbatch b.sh && sbatch c.sh"),
    (None, f"cat > {F}/job.sh <<'EOF'\n#!/bin/bash\nrm -rf /old\nEOF\nsbatch {F}/job.sh"),
    ("path-outside", "bash -s <<EOF\nrm -rf /old\nEOF"),
]
SSH = [  # (expected rule or None, tool, arguments)
    (None, "ssh", ["-o", "BatchMode=yes", "ares", "-T", "ls", "-la"]),
    ("host", "ssh", ["helios", "hostname"]),
    ("option", "ssh", ["ares", "-oProxyCommand=touch /tmp/x", "ls"]),
    ("option", "ssh", ["-i", "key", "ares"]),
    ("scancel-filter", "ssh", ["ares", "scancel", "--me"]),
    (None, "scp", ["-r", "/tmp/w/a.py", f"ares:{F}/"]),
    (None, "scp", [f"ares:{F}/x.csv", "/tmp/w/"]),
    ("private", "scp", ["ares:.bash_history", "/tmp/w/"]),
    (None, "scp", ["/tmp/w/facts.sh", "ares:cyfronet-hpc/"]),
    ("path-outside", "scp", ["/tmp/w/a.py", "ares:"]),
    ("local-path", "scp", [f"ares:{F}/x", "/etc/x"]),
    ("host", "scp", ["/tmp/w/a.py", "helios:x"]),
]
# Slurm's record can be incomplete just after submission: the guard must wait, not cancel
row = {"User": "me", "Submit": "2026-02-01", "ReqTRES": "cpu=1,mem=2G", "ReqCPUS": "1", "Account": "<grant>-cpu", "TimelimitRaw": ""}
answers = [[], [row], [{**row, "TimelimitRaw": "5"}]]
g.records, g.on_cluster, guard.time.sleep = lambda which: answers.pop(0), lambda command: 1 / 0, lambda seconds: None
entry = {"jobs": [], "refused": None}
g.inspect("333333", entry, print)
assert entry == {"jobs": ["333333"], "refused": None}, entry
g.jobs.pop("333333")

bad = 0
for want, *call in CASES + SSH:
    got = g.check(call[0]) if len(call) == 1 else g.decide(call[0], "/tmp/w", call[1], 0)[0]
    if (got and got["rule"]) != want:
        bad += 1
        print(f"WRONG: wanted {want}, got {got}: {call}")
print(f"{len(CASES + SSH) - bad} of {len(CASES + SSH)} correct")
raise SystemExit(bad > 0)
