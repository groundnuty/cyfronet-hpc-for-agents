# cyfronet-hpc-for-agents

A skill that teaches an AI coding agent to run its own work on the supercomputers of
ACK Cyfronet AGH: Athena, Ares and Helios.

You give the agent a task. If it needs HPC, the agent submits the jobs, waits for them
without wasting your tokens, repairs failures, brings the results back and tells you
what it used.

**Status:** the skill passes [four short tests](evals/first-results.md). Long runs and GPU work are
not tested. Corrections are welcome.

## Getting started

**1. Install the skill** with the [GitHub CLI](https://cli.github.com) (version 2.90 or newer; you
do not have to log in):

| Tool | Install |
|---|---|
| Claude Code | `gh skill install groundnuty/cyfronet-hpc-for-agents run-jobs-on-cyfronet-hpc --scope user --agent claude-code` |
| Codex | `gh skill install groundnuty/cyfronet-hpc-for-agents run-jobs-on-cyfronet-hpc --scope user --agent codex` |
| OpenCode | `gh skill install groundnuty/cyfronet-hpc-for-agents run-jobs-on-cyfronet-hpc --scope user --agent opencode` |
| Antigravity | `gh skill install groundnuty/cyfronet-hpc-for-agents run-jobs-on-cyfronet-hpc --scope user --agent antigravity` |

`gh skill install --help` lists the names of other tools. Without the GitHub CLI, copy the folder
[`skills/run-jobs-on-cyfronet-hpc`](skills/run-jobs-on-cyfronet-hpc) into the skills folder of
your tool; [`docs/setup.md`](docs/setup.md#2-install-the-skill) has the commands. Update later with
`gh skill update run-jobs-on-cyfronet-hpc`.

**2. Check your access.** You need a PLGrid account with an active grant. `ssh ares true` has to
work without asking for a password; [`docs/setup.md`](docs/setup.md) shows the SSH settings.

**3. Let the agent use SSH.** OpenCode can do it right away. Codex and Antigravity ask first, and
so may Claude Code: [what to allow, and what that means](docs/setup.md#4-decide-what-the-agent-may-do-over-ssh).
The agent works under your login, so please read this part.

**4. Give it a task,** in your own words:

> Run `analysis.py` on Ares for the three files in `data/` and collect the results here.

> Train the model in this folder on one A100. I can spend 40 GPU-hours, and I need it by Friday noon.

The agent should notice by itself that it needs the skill. If it does not, name it: type
`/run-jobs-on-cyfronet-hpc` in Claude Code, `$run-jobs-on-cyfronet-hpc` in Codex, or write "use the
skill run-jobs-on-cyfronet-hpc" in any tool. A [one-line reminder](docs/setup.md#3-add-a-reminder)
in your tool's instructions helps, above all with smaller models.

## How it behaves

- **It lets the agent work.** The agent does not ask before each job. It stops only when
  it would touch something that is not its own, needs a password or the PLGrid Portal,
  finds no grant that covers the job, or would change your experiment or its cost.
- **It contains no limits, quotas or prices.** Three small scripts read them from the
  cluster at that moment, because they differ between clusters and change.
- **It does not repeat the [Cyfronet documentation](https://docs.hpc.cyfronet.pl).** It
  links to it and adds only what an agent would otherwise get wrong.
- **It is short:** a main file of about 1,500 words and three pages for special cases.

## What is here

| Path | Contents |
|---|---|
| [`skills/run-jobs-on-cyfronet-hpc/`](skills/run-jobs-on-cyfronet-hpc/SKILL.md) | The skill: main file, three reference pages, three scripts |
| [`docs/setup.md`](docs/setup.md) | Installation and permissions, for Claude Code, Codex, OpenCode and Antigravity |
| [`evals/`](evals/README.md) | Tests on the real clusters, with your own account; [results](evals/first-results.md) |
| [`research/`](research/README.md) | Design decisions with their evidence, reports and papers |

## The scripts on their own

They are also useful to people. On a login node:

| Script | Tells you |
|---|---|
| `facts.sh` | Your accounts and hours left, quotas, the partitions you can use, limits |
| `check-job.sh job.sh` | What the job can cost at most, and whether your grant covers it. Slurm's own dry run does not check that |
| `wait-jobs.sh <jobid>` | Nothing, until the jobs have ended or a time you set has come |

## Contributing

If a statement is wrong or out of date, open an issue with the command that shows it.
Changes to the skill should come with a reason that can be checked: output from a
cluster, a page of the documentation, or a run in `evals/`. Please keep it short: if an
agent gets something right without being told, it does not belong here.

[MIT licence](LICENSE).
