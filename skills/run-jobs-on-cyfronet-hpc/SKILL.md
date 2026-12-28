---
name: run-jobs-on-cyfronet-hpc
description: "Run your own Slurm jobs on the Cyfronet (PLGrid) supercomputers Athena, Ares and Helios over SSH: submit, wait, fix failures, collect results. Use when a task needs HPC, a GPU (A100, GH200), many CPU cores, large memory or a long run and the user has Cyfronet or PLGrid access, or when a Cyfronet job, grant, queue, quota or scratch storage comes up. Not for other computing centres."
---

# Run jobs on Cyfronet HPC

You have a task that needs Athena, Ares or Helios. Do the HPC part yourself, from
the first submission to the collected results. What you know about Slurm, Linux,
Python and containers applies. This file covers what is different here and how to
work without someone watching.

## Decide for yourself, stop in four cases

Submitting, resubmitting and cancelling your own jobs needs no permission. Stop
and ask the user only when:

1. you would change, cancel or delete something you did not create;
2. a password or the PLGrid Portal is needed;
3. no grant fits, or its hours do not cover the job;
4. a fix would change the experiment itself, or cost much more than planned.

If the user gave a budget or a deadline, that is a limit too. Count the worst case of
everything you submitted for this task, arrays and retries included, and do not submit
a job that takes the total past it.

On the cluster, work only in folders you created and in `cyfronet-hpc`. The rest of
the user's files are private: do not look through them, their shell history or
other projects for accounts, keys or examples. When something is refused, report
it instead of searching for a way around it.

## Connect

Use the SSH aliases `athena`, `ares` and `helios` (without aliases:
`<login>@ares.cyfronet.pl`, and so on). Send one plain command per call:

```bash
ssh ares 'squeue --me'
```

If a command is not found, use a login shell: `ssh ares 'bash -lc "squeue --me"'`.

| Message | Cause and action |
|---|---|
| `Operation not permitted`, `Network is unreachable`, `Could not resolve host` | Probably the sandbox of your own tool. Tell the user, and ask them to allow this command. Do not work around the sandbox |
| `Permission denied` | The login was refused, or the sandbox hides the key. Stop and show the user the message. Do not keep trying: repeated failures block the address |
| `HOST IDENTIFICATION HAS CHANGED` | Ask the user. Do not delete keys or turn the check off |
| Asks for a password, or hangs | Ask the user to make `ssh ares true` work without a prompt |

Copy the three scripts from this skill's `scripts` folder to each cluster you use:

```bash
ssh ares 'mkdir -p cyfronet-hpc'
scp <skill folder>/scripts/facts.sh <skill folder>/scripts/check-job.sh <skill folder>/scripts/wait-jobs.sh ares:cyfronet-hpc/
```

`<skill folder>` is the folder that holds this file.

## Ask the cluster for every limit

Time limits, hours left, quotas and cleaning rules can differ between clusters
and change without notice. Read them; do not rely on memory or an old script.

```bash
ssh ares 'bash -l cyfronet-hpc/facts.sh'                    # overview
ssh ares 'bash -l cyfronet-hpc/facts.sh grants partitions'  # chosen sections
```

Sections: `grants`, `quotas`, `partitions`, `limits`, `jobs`, `scratch`, `tools`.
The site's own commands behind them take `--help`: `hpc-grants`, `hpc-fs`,
`hpc-jobs`, and `hpc-jobs-history`, which shows the efficiency, peak memory and
billed hours of finished jobs. Never run `hpc-scratch` on Ares: any argument, even
`--help`, moves `$SCRATCH`.

## Choose where to run

| Work | Cluster and partition | Account ends in |
|---|---|---|
| CPU | Ares or Helios, `plgrid` | `-cpu` |
| More memory than a normal node has | Ares or Helios, `plgrid-bigmem` | `-cpu-bigmem` |
| GPU on x86 (A100) | Athena, `plgrid-gpu-a100` | `-gpu-a100` |
| GPU on ARM (GH200) | Helios, `plgrid-gpu-gh200` | `-gpu-gh200` |
| Short tests, one job at a time | `plgrid-now` on any of them. It has no GPUs on Helios: use `plgrid-gpu-gh200` with `--qos=now` there | as above |

`facts.sh partitions` lists the others. Pass the account to `-A` exactly as
`facts.sh grants` prints it. Each grant is meant for its own research: use the one
that the user named or whose name fits the task. If you cannot tell, take the one with
the most hours left and say which. Stay with it: never move to another grant because
one was refused.

## Do the work

1. **Copy the project** into a new folder in `$SCRATCH` on the cluster and work there.
2. **Write the job script.** Always set account, partition, time, nodes, CPUs and
   memory. Without `-A` Slurm charges a default grant, maybe the wrong one, and the
   default time is short. `--mem` is per node, so without `--nodes` the tasks may be
   spread out and that memory billed on every node.
3. **Start small if the code has never run on that cluster:** a few minutes on a
   tiny input. A typo found after two days in a queue costs two days.
4. **Check it** with `check-job.sh`, which compares the worst-case cost with the
   hours left. Slurm accepts jobs that the grant cannot pay for.
5. **Submit,** and at once write the job ID, cluster, purpose and results path to
   `hpc-jobs.md` in your local project. If no ID came back, look before you submit
   again: `sacct -X -S now-1hour -o JobID,JobName,Submit,State`.
6. **Wait** with `wait-jobs.sh`, not by checking yourself.
7. **Verify.** `COMPLETED` only means exit code 0. Check the log and that the
   expected files exist.
8. **If it failed,** find the cause at the end of the log and in
   `sacct -j <jobid> -o JobID,State,ExitCode,Elapsed,Timelimit,MaxRSS,ReqMem`,
   fix that cause and resubmit. If the same failure comes back, your diagnosis is
   wrong: look again before spending more hours.
9. **Report** what ran, where the results are, the hours used, and what did not
   work.

Cancel by job ID, and only IDs from `hpc-jobs.md`. The user may have other jobs
under the same login.

### A complete example

`job.sh`, in the project folder. `<account>` and `<group>` come from
`facts.sh grants`:

```bash
#!/bin/bash -l
#SBATCH --job-name=train --partition=plgrid-gpu-a100 --account=<account>
#SBATCH --nodes=1 --gres=gpu:1 --cpus-per-task=8 --mem=60G --time=02:00:00
#SBATCH --output=%x-%j.log
OUT=$PLG_GROUPS_STORAGE/<group>/train/$SLURM_JOB_ID
mkdir -p "$OUT"
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
# load modules or activate the environment here
python3 train.py --results "$OUT"
```

```bash
ssh athena 'mkdir $SCRATCH/<new name> && echo $SCRATCH/<new name>'     # fails if it exists: take another name
scp -r project athena:<dir>/                                           # <dir> is the printed path; repeat to update
ssh athena 'cd <dir>/project && bash -l ~/cyfronet-hpc/check-job.sh job.sh'
ssh athena 'cd <dir>/project && sbatch --parsable job.sh'
ssh athena 'bash -l cyfronet-hpc/wait-jobs.sh <jobid>'                 # in the background
ssh athena 'tail -n 40 <dir>/project/train-<jobid>.log'
scp -r athena:<results path> results
```

A CPU job is the same without `--gres`, on `plgrid`.

## Wait without checking

Run this as a background command, so that its exit wakes you:

```bash
ssh ares -o ServerAliveInterval=60 'bash -l cyfronet-hpc/wait-jobs.sh <jobid>[,<jobid>] --until "<YYYY-MM-DD HH:MM>"'
```

| Exit code | Meaning |
|---|---|
| 0 | All jobs completed successfully |
| 1 | All ended, at least one failed |
| 2 | With `--started`: a job left the queue |
| 3 | The `--until` time came first: change the plan while there is time |
| 4 | Slurm gave no clear answer for too long |
| 255 | The connection dropped; the jobs are not affected. Run it again. If that happens twice, run `ssh ares true` and read the message |

If your tool cuts off long commands and cannot run them in the background, call it
with the longest limit your tool allows and repeat it until it reports.

The script notices the end of a job after about a tenth of its run time, five minutes at
most. If you learn earlier that the job has ended, for example because the user asked you
to check, stop its waiting command.

Leave out `--until` if nothing depends on the time. With a deadline, set it early
enough to try something else. If your tool does not wake you when a background
command ends (Codex does not), or you may be closed before the job ends, read
[references/waiting.md](references/waiting.md).

## What goes wrong here

- **Athena is for GPU jobs only.** CPU work there can get the account suspended.
  Its default partition rejects normal grants, so always pass `-p`.
- **The GH200 nodes of Helios are ARM (`aarch64`);** its login and CPU nodes are
  x86. Build environments inside a job on a GPU node and pick ARM container
  images. Installation: https://docs.hpc.cyfronet.pl/supercomputers/gpu
- **Computations on a login node are killed without notice.** Compile and install
  in a job. The waiting script is fine, because it only sleeps.
- **Do not count on submitting jobs from inside a job.** Submit follow-up steps
  from the login node, see [references/waiting.md](references/waiting.md).
- **`Invalid account` can mean that the hours are used up,** not only a wrong name.
  `facts.sh grants` tells which.
- **Memory counts as cores.** Asking for more than a core's share bills extra
  cores. A GPU's share of CPUs and memory is included in its price.
- **Programs see every core of the node.** Set `--cpus-per-task`, and take thread
  and worker counts from `$SLURM_CPUS_PER_TASK`.
- **`$SCRATCH` is cleaned** by file age, and completely if you submit no job for
  some time.
- **`tail -f` with a filter behind it stays running** on the login node after the
  connection is closed. Filter on your side: `ssh ares 'tail -f <log>' | grep <text>`.
  The same goes for commands you give to the user.
- **Finished jobs disappear** from `squeue` and `scontrol` within seconds. Use
  `sacct`. There is no `seff`.
- **MPI programs start with `mpiexec`:** https://docs.hpc.cyfronet.pl/software/openmpi
- **Start predictions are usually too pessimistic.** A job predicted for tomorrow
  may start at once, so submit it anyway.

## Read when you need it

| Need | Read |
|---|---|
| Other ways to wait, follow-up jobs, laptop off, long GPU queues, many short steps | [references/waiting.md](references/waiting.md) |
| Containers; a database or model server inside a job | [references/services-and-containers.md](references/services-and-containers.md) |
| Where data, environments and results belong; moving data; S3 | [references/storage.md](references/storage.md) |
| Site rules for one program (licences, wrappers) | https://docs.hpc.cyfronet.pl/software/applications |
| Everything else | https://docs.hpc.cyfronet.pl |
| Something is broken on their side | Draft a ticket for the user: https://helpdesk.plgrid.pl |
