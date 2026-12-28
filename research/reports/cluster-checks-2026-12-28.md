# What the clusters offer an agent (checked 2026-12-28)

Evidence: read-only checks on the login nodes of Athena, Ares and Helios, and a few
small test jobs on Ares and Helios.

## Learning that a job changed state

| Mechanism | Athena | Ares | Helios | Usable by a normal user |
|---|---|---|---|---|
| `--mail-type` (`MailProg` set in `scontrol show config`) | set | set | set | Yes. Emails arrived from Ares and Helios without `--mail-user`; Athena was not tried. Six Cyfronet docs pages do not mention it |
| `strigger` | administrators only | same | same | No. Man page: "This command can only set triggers if run by the user SlurmUser unless SlurmUser is configured as user root" |
| `scrontab` | disabled | disabled | disabled | No |
| `crontab` on the login node | present | present | present | Still polling, and tied to one login node |
| `sbatch --wait` | yes | yes | yes | Short jobs only. It polls the controller itself, see `waiting-for-long-jobs.md` |
| Dependency jobs (`afterany`, `afterok`) | yes | yes | yes | Yes, the next step runs with no agent involved |

## Commands that describe the environment

- **All three clusters** (`/opt/cyfronet/bin`): `hpc-grants` (grants and hours,
  `-s` short, `-a` active), `hpc-fs` (quotas for space and file count),
  `hpc-jobs` (own jobs with efficiency), `hpc-jobs-history` (finished jobs,
  efficiency, billed hours), `hpc-grant-jobs`, `ssh_slurm`. All but the last
  two answer `--help`.
- **Ares only:** `hpc`, `hpc-scratch`. Any argument to `hpc-scratch` moves
  `$SCRATCH`, so never run it with `--help`.
- **Hidden from plain `sinfo`:** `plgrid-services` shows only with `sinfo -a`.
  It exists on all three with a 14-day limit. Access is by Unix group: compare
  `AllowGroups` in `scontrol show partition plgrid-services` with `id -Gn`.
- **Scratch rules:** only in `/etc/motd`.

## Why numbers must be read live

- Helios's MOTD gave **20** days without a job as the limit for deleting all of
  `$SCRATCH` on 2026-11-30, and **30** days on 2026-12-28.
- Helios runs a newer major version of Slurm than Athena and Ares.
- `MaxArraySize` is 10001 on Helios and 20001 on the others; `plgrid-now`
  allows 1 h on Athena and 12 h on Ares and Helios.

## What a job can do (one small CPU job each, 2026-12-28)

| | Ares | Helios |
|---|---|---|
| Containers on compute nodes | works | works |
| `apptainer exec docker://debian:12-slim` | works | works |
| Internet over HTTPS (PyPI, GitHub, Docker Hub) | yes | yes |
| `docs.hpc.cyfronet.pl` from a job | refused | refused |
| `sbatch` from inside a job | refused | refused |
| `$TMPDIR` | on Lustre scratch | on Lustre scratch, although its path is `/tmp/<job>` |
| Start predicted by `sbatch --test-only` | at once | 42 hours later |
| Actual start | at once | at once |

Temporary storage inside a job:

| | Ares | Helios |
|---|---|---|
| 2,000 small files on scratch | 537 to 600 ms | 784 to 923 ms |
| The same on a memory disk (`-C memfs`) | 22 ms | 45 ms |
| `-C localfs` | accepted, but only 97 MB | submission refused |
| `/tmp` outside `$TMPDIR` | memory, 1 GB | memory |

Holding an allocation and running a server in it, on both clusters:

- A step in a running job (`srun --jobid=<id> --overlap`) started in 0.16 to
  0.18 s, and two steps ran at the same time.
- A web server in a job answered from the login node and through an SSH tunnel.
- `srun` read the rest of a script that was sent over SSH. `< /dev/null` stops it.
- Containers saw `$HOME` and `$SCRATCH`, but group storage only with
  `-B "$PLG_GROUPS_STORAGE"`.

Short GPU jobs on Helios: with `--qos=now` one started after one second. For the same
job without it, `sbatch --test-only` predicted a wait of 15 hours.

Follow-up jobs and parallel steps, on both clusters:

- An `afterok` job stayed in the queue as `DependencyNeverSatisfied` when the
  first job failed. With `--kill-on-invalid-dep=yes` it was cancelled.
- Submitting an `afterok` job after the first job had failed was refused.
- Two parallel steps started with `--overlap` ran on the same two cores. With
  `--exact` each had its own.

No test jobs ran on Athena, because every job there needs a GPU.
