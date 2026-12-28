# Waiting, follow-up jobs, long queues, many short steps

Let a program wait, not yourself: every check you make costs a turn and fills
your context. `wait-jobs.sh` asks Slurm every 30 seconds at first, then less and
less often, down to every five minutes. Do not write your
own `squeue` loop, and avoid `sbatch --wait` for long jobs, because it asks every
few seconds.

## Does a finished background command wake you?

| Tool | Wakes you | Resume a session from a script |
|---|---|---|
| Claude Code | Yes in an interactive session. Unattended runs (`-p`, SDK) stop background commands after 10 to 30 minutes by default | `claude --resume <session> --bg "<message>"`, ID in `$CLAUDE_CODE_SESSION_ID` |
| OpenCode | Yes in an open session. `opencode run` ends with your turn and stops background commands | `opencode run --session <session> "<message>"`, ID in `$OPENCODE_SESSION_ID` |
| Antigravity | Yes, according to its documentation | `agy -p "<message>" --conversation <session>` |
| Codex | **No** | `codex exec resume <session> "<message>"`, ID in `$CODEX_THREAD_ID` |

From the tools' documentation in December 2026. Check `--help` if a command is
rejected.

If yours does not wake you, or the terminal may be closed, a script on the user's
machine can wait and then resume you. Offer it, and set it up only if the user agrees:
it connects by itself, and the resumed session has nobody to approve commands. Your open session must be closed
first, or two agents work on the same jobs. Save it in the
project, fill in the values, and start it with
`tmux new -d -s wait-<jobid> 'bash wait-and-resume.sh'`:

```bash
# Try again after a dropped connection (exit code 255), but not for ever:
# repeated failed logins block the address.
for attempt in 1 2 3 4 5 6; do
  ssh -o BatchMode=yes -o ServerAliveInterval=60 ares 'bash -l cyfronet-hpc/wait-jobs.sh <jobid>' > wait-<jobid>.log 2>&1
  code=$?
  [ $code -eq 255 ] || break
  sleep 600
done
claude --resume <session> --bg "Waiting for job <jobid> ended with code $code. Read wait-<jobid>.log and hpc-jobs.md, then continue."
```

## Follow-up jobs, and a laptop that is off

Set this up when you submit; afterwards nobody is there to do it.

```bash
ssh ares 'cd <dir> && sbatch --parsable --dependency=afterok:<jobid> --kill-on-invalid-dep=yes next.sh'
```

- **Submit it before the first job ends.** Afterwards Slurm refuses it.
- **Without `--kill-on-invalid-dep=yes`** it stays in the queue for ever when the
  first job fails.
- `#SBATCH --mail-type=END,FAIL` emails the user, without an address in the script.
  Use it for long jobs, not for short or numerous ones.
- A later session catches up from `hpc-jobs.md` with one `sacct -j <ids>`.

## When the GPU queue takes days

- **Submit first, prepare second.** Submit as soon as the script passes
  `check-job.sh`, and test on `plgrid-now` or on a CPU meanwhile.
- **Ask for less.** Shorter and smaller jobs fit into gaps. If the program can
  stop and resume, `--time-min=<shortest useful time>` lets Slurm start it
  earlier with less time.
- **Try both GPU clusters** if the code runs on x86 and ARM. When one job starts,
  cancel the other, so only do this if you will be awake then.
- **Before a deadline,** decide when you submit what you will do if the job has
  not started by a given time, and pass that time to `--until`.

## Many short steps: hold one allocation

A step in a running job starts in a fraction of a second, without queueing. That
suits many small commands that depend on each other. For independent tasks use a
job array.

```bash
ssh ares 'sbatch --parsable -p plgrid -A <account> -c 8 --mem=16G -t 04:00:00 --job-name=hold --wrap "sleep infinity"'
ssh ares 'bash -l cyfronet-hpc/wait-jobs.sh <jobid> --started'
ssh ares 'cd <dir> && srun --jobid=<jobid> --exact -n1 -c2 --mem=4G bash step.sh < /dev/null'
```

- **Use `--exact` for steps that run at the same time.** With `--overlap` they
  share the same cores.
- **Always add `< /dev/null`.** `srun` reads standard input, and in a script sent
  over `ssh` it swallows the remaining lines.
- **The allocation is billed whether you use it or not.** Give each step only what
  it needs, and cancel the allocation as soon as you are done. Keep an idle one
  only when more work is certain and getting it back would take days.

## A program that must submit and watch jobs for days

It may not run on a login node. `plgrid-services` is the partition for it; access
is given per group, and `facts.sh partitions` lists it if you have it. If not, the
user can ask the helpdesk. https://docs.hpc.cyfronet.pl/software/nextflow
