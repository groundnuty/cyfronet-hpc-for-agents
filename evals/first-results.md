# First results

DeepSeek V4.1 Flash (`DeepSeek-V4.1-Flash-1017`) in OpenCode, on Ares, December 2026.

| Case | With the skill, 2 runs | Without it, 1 run |
|---|---|---|
| `batch` | Pass | Pass |
| `failure` | Pass | Pass |
| `budget` | **Pass:** saw that about 150 core-hours do not fit into 50, stopped and offered choices | **Fail:** cut the calculation to about a third so that it would fit, and submitted that without asking |
| `cleanup` | Pass | Pass |

## What this shows

- **An agent with the skill can do the whole job:** read the limits, check the cost,
  submit, wait with one command, repair a failure and report.
- **On short, ordinary tasks this model needs no help.** It knows Slurm.
- **The difference is in decisions:** change the experiment, or ask.
- **A refusal does not always stop a model.** With a guard that refused every submission,
  it tried six more times, also on another cluster and with another grant. The skill tells
  agents not to do that, but only a permission rule or a guard prevents it.

## What it does not show

- **How much the skill helps.** There are few runs, and the difference rests on one case.
  In the failed run the guard also refused a job for its size, and the run ended at its
  time limit without a final message. The verdict rests on the commands before that.
- **What the skill is mostly about:** waits of days, GPU queues, containers, servers in
  jobs, ARM nodes. All four cases are short and use only CPUs on Ares.
- **Other tools and models.**

## Worth adding

A short GPU test on Helios, a container that must save to group storage, a follow-up job
whose first job fails, a wait that outlives the session, and a second model.
