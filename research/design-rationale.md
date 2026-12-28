# Why the skill is designed this way

Each decision, the reason for it, and the evidence behind it. Written
2026-12-28, before the skill. Update a decision here when a test or a new
source changes it.

**Kinds of evidence:** *checked* = seen by us on Athena, Ares or Helios;
*measured* = a published experiment; *official* = a vendor's or centre's own
documentation; *practice* = what existing skills do; *judgement* = our own
reasoning, with no direct source.

## Starting point

The skill is written from scratch. The idea came from an earlier, unpublished
skill made at ACK Cyfronet AGH, which helps one person work through one job at a
time and asks before every submission. An agent that has to do its own HPC work
needs something else: freedom to run its own jobs, a way to wait for hours, and
only the facts it cannot find by itself. No text or code from the earlier skill
is used here.

## Decisions

### D1. Write one new skill

- **Why:** similar skills installed together compete with each other, and one
  task often touches several clusters, storage and access at once.
- **Evidence:** *measured:* a similar skill installed alongside takes one in
  five runs from the right one ([2610.11647](https://arxiv.org/abs/2610.11647));
  *judgement:* no source covers one site with several clusters.
- **Rejected:** separate skills per topic; one variant per agent tool or model.

### D2. The reader is one agent that has a task needing HPC

- **Why:** a fleet is an advanced case, and a beginner's tutorial is a
  different product. One agent with a job to finish is what both share.
- **Evidence:** *judgement* (the project owner's decision).

### D3. The agent works alone and stops in four cases

It submits, watches, fixes, resubmits and cancels its own jobs. It stops when it
would touch jobs or data that are not its own, when it needs a password or the
PLGrid Portal, when no grant fits, or when a fix would change the experiment or
cost much more. If several grants fit, it picks the matching one, says which, and does
not move to another after a refusal.

- **Evidence:**
  - *practice:* the fourth case comes from the
    [NSCC agent](https://github.com/LBWSquare666/nscc-agent/blob/498c0153f90d5e08670ecb392ea21928ca0f672f/plugins/nscc-agent/skills/nscc/SKILL.md#L63).
    Centres disagree:
    [NERSC](https://github.com/NERSC/coding-agents/blob/b1ee22b3b3f64193c6b6b34f211789fdafe93591/claude/.claude/CLAUDE.md#L8)
    wants approval for every job,
    [Alberta](https://github.com/ualberta-rcg/drac-agent-skills/blob/c96e5b385220ce5f0ff3c0acb74b75d7e5fe8c68/etc/claude-code/CLAUDE.md#L14-L25)
    only for large ones.
  - *measured, against us:* agents stop correctly in only 49 to 94% of the HPC
    failures that need a person
    ([2612.38027](https://arxiv.org/abs/2612.38027)), and act outside their
    authority less often when they ask first
    ([2610.27548](https://arxiv.org/abs/2610.27548)).
- **Consequence:** stopping is what the tests must check hardest. A hard limit on
  hours has to be enforced outside the skill. People who want approvals can leave
  out the allow rule for `ssh` in their agent tool.

### D4. No numbers that a command can report

- **Why:** limits differ between clusters and change without notice.
- **Evidence:**
  - *checked:* Helios deleted unused scratch after 20 days on 30 November and
    after 30 days on 28 December. `plgrid-now` allows 1 hour on Athena and 12 on
    Ares and Helios. Helios runs a newer Slurm than the others
    ([cluster checks](reports/cluster-checks-2026-12-28.md)).
  - *practice:* Cirrus's skill says
    [24 hours](https://github.com/EPCCed/skills.cirrus.ac.uk/blob/2e2c912701c042fb02ebae7b30befa12949e1a5e/site/plugins/cirrus/skills/slurm/SKILL.md#L53)
    where its [documentation](https://docs.cirrus.ac.uk/user-guide/batch/) says
    48. CSCS found an error in
    [its own table](https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/probes/README.md#L7).
  - *measured:* agents followed an outdated instruction file in 90.1% of choices
    ([2610.30571](https://arxiv.org/abs/2610.30571)).

### D5. Teach the site's own commands, through one read-only script

- **Why:** `hpc-grants`, `hpc-fs`, `hpc-jobs` and `hpc-jobs-history` report
  hours, quotas and efficiency on every cluster, and no model knows them.
- **Evidence:** *checked:* present on all three clusters. *practice:* CSCS's
  probe script is the model to follow
  ([skill](https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/skills/cscs-cluster-probes/SKILL.md),
  [script](https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/probes/probe.sh)).

### D6. Only what the agent would otherwise get wrong; link to the rest

- **Evidence:**
  - *official:* OpenAI says to avoid "copied manuals, exhaustive catalogs, and
    generic tutorials already available from authoritative sources"
    ([skill-creator](https://raw.githubusercontent.com/openai/codex/main/codex-rs/skills/src/assets/samples/skill-creator/SKILL.md)).
  - *practice:* CSCS's
    [scope rule](https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/skills/cscs-alps/SKILL.md#L10)
    lists "only where Alps differs from what you would expect".
  - *measured:* 92 of 98 public software skills changed nothing significantly
    ([2603.15401](https://arxiv.org/abs/2603.15401)). In
    [UC Davis's test](https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/BENCHMARKS.md#L20)
    help with debugging jobs made no difference (one run each).

### D7. A main file of about 1,500 words, with short pages one level deep

- **Evidence:**
  - *measured:* compact and standard skills gained 19 to 21.5 points, exhaustive
    ones 0.7, on only 5 tasks
    ([2602.12670](https://arxiv.org/abs/2602.12670)). A second level of links
    never helped ([2607.17598](https://arxiv.org/abs/2607.17598)).
  - *official:* after compaction Claude Code keeps only the first 5,000 tokens
    of a skill ([docs](https://code.claude.com/docs/en/skills.md)), so hard rules
    come first.

### D8. Call it `run-jobs-on-cyfronet-hpc`

- **Why:** Codex CLI 0.176.0 and later shows the model only names, not
  descriptions, so the name must describe the task.
- **Evidence:** *official:* [Codex docs](https://developers.openai.com/codex/skills.md).

### D9. Use only what works in every tool

Frontmatter with `name` and `description` only, no commands that run at load
time, no tool-specific variables, and plain `ssh <alias> '<command>'` calls.

- **Why:** in Codex and Antigravity, and in Claude Code when its sandbox is on,
  `ssh` needs permission, and that permission is matched on simple commands.
- **Evidence:** *official*, collected in
  [harness and model differences](reports/harness-and-model-differences.md).
  Read from documentation and source code, not yet tried.

### D10. Add a one-line reminder to each tool's always-loaded instructions

- **Why:** the main failure of weaker models is not loading the skill at all.
- **Evidence:** *measured:* three open models loaded the right skill in 32 to 34%
  of runs, against 94 to 97% for Claude and GPT-5.5
  ([2608.04828](https://arxiv.org/abs/2608.04828)). That a reminder fixes it here
  is *judgement*.

### D11. A small script does the waiting, not the agent

The script asks Slurm often at first and then every five minutes, exits when the
job changes state, and so wakes the agent. It also ends at a set time, so that a job still queued
before a deadline is noticed. Steps already known are submitted as dependent
jobs. Slurm's email covers a laptop that is switched off.

The script runs on the login node, called by one plain `ssh` command. A dropped
connection ends that command, and the agent runs it again. A local wrapper would
survive the drop but hide `ssh` from the permission rules of three tools (D9).

- **Why:** every check by the agent costs a turn and context. Checking every five
  minutes for 48 hours is 576 agent turns, or one if a script does it.
- **Evidence:**
  - *checked:* user triggers and scheduled Slurm jobs are not available on any of
    the three clusters.
  - *checked:* Slurm's start estimate can be far too pessimistic. For a one-core
    job Helios predicted a wait of 42 hours, and it started at once.
  - *official:* `sbatch --wait` is itself a polling loop
    ([source](https://github.com/SchedMD/slurm/blob/slurm-26.05/src/sbatch/sbatch.c)).
  - *measured:* agents given a choice of how to wait often just slept
    ([2607.10081](https://arxiv.org/abs/2607.10081)), so the skill prescribes one
    way.
  - *practice:* the NSCC agent's
    [`wait` command](https://github.com/LBWSquare666/nscc-agent/blob/498c0153f90d5e08670ecb392ea21928ca0f672f/plugins/nscc-agent/skills/nscc/SKILL.md#L59).

### D12. Explicit enough for small models, not bossy for strong ones

Define every placeholder, give one default and one full example, and leave out
emphasis, long recipes and reminders to double-check.

- **Evidence:** *measured:* in the closest study to ours, all five fixes that
  helped removed ambiguity
  ([2611.31480](https://arxiv.org/abs/2611.31480)); templates that override the
  task cost up to 17 points ([2603.15401](https://arxiv.org/abs/2603.15401)).

### D13. Tests live in this repository and check actions on the real clusters

They sit in `evals/`, outside `skills/`, so that installing the skill does not
install them. Account, grant and cluster names come from a local settings file
that is not committed, and neither are raw logs. Results are read from Slurm's
records and a log of commands, not from what the agent says.

- **Why:** the repository should be the whole package to work on together, and a
  written answer does not show whether an agent can submit, wait or cancel.
- **Evidence:** *practice:* no standard exists. Of 34 repositories, 7 keep tests
  inside the skill, 5 elsewhere in the repository, 3 in a separate one, and 19
  publish none ([survey](reports/skills-in-the-wild.md)). The evaluation report
  preferred a separate private repository for the heavy tests, mainly because of
  private data; keeping that out of the tests removes the reason.
- **First round, kept short on purpose:** the newest DeepSeek that Cyfronet
  hosts, through OpenCode, on a few small tasks. It checks that the skill works
  well enough to show to people, not how much it helps. GLM 5.3 is next. Qwen 3
  is skipped; Qwen 4 is worth adding if Cyfronet hosts it.
- **Result:** [first run](../evals/first-run-2026-12-28.md). All four cases passed with
  the skill. Three also passed without it, so short ordinary tasks do not show its
  value.
- **Rejected:** a simulated cluster, since real ones are available; a large
  evaluation before anyone has seen the skill.

### D14. Facts come from the clusters and real use, not from a model's memory

- **Why:** a model is writing this skill, and that is a known weakness.
- **Evidence:** *measured:* skills that models wrote for themselves scored 8 to
  11.5 points below no skill ([2602.12670](https://arxiv.org/abs/2602.12670)).
- **Consequence:** every site fact is re-checked on the clusters before it goes
  in. A comparison with no skill at all comes after the first round (D13).

## Where the sources disagree

| Question | One side | Other side | What we do |
|---|---|---|---|
| Approval for each job | NERSC, Isambard | NSCC agent; Alberta for small jobs | D3 |
| Where tests live | Inside the skill: agentskills.io, NVIDIA | Beside it: Claude Code plugins. Separate: superpowers | D13 |
| Waiting for a job | `sbatch --wait`: Alberta, UC Davis | It polls, and by our reading of the source can miss a failure | Own script, D11 |
| Bundled documentation | Anthropic: include it | OpenAI: avoid copied manuals | Link, D6 |
| Detail | Helps some small models | Hurts strong ones | D12 |

## Settled by test jobs on 2026-12-28

Containers run on the compute nodes of Ares and Helios, and jobs there can reach
the internet, so a job can send its own message when it ends
([cluster checks](reports/cluster-checks-2026-12-28.md)).

Slurm's email arrives from both clusters, without an address in the job script.

## Not settled yet

1. Does a finished script wake a Claude Code session that was stopped for being
   idle?
2. How is a limit on hours enforced outside the skill (D3)?
3. What do the common skill installers copy? This was read from their source and
   not tried.
