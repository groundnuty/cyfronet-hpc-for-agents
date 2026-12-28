# Waiting for long Slurm jobs without polling by the model

How an agent on a laptop can learn, hours or days later, that a remote Slurm
job started, finished or failed. Quotes are verbatim. "Inference" marks a
conclusion that no source states. Facts about the Cyfronet clusters come from
[`cluster-checks-2026-12-28.md`](cluster-checks-2026-12-28.md); nothing else here
was tried on a cluster.

## Recommendation

**A cron entry is still polling. What matters is who polls.**
Something must turn a cluster event into a local one. A shell script of about 30 lines
does that for one tiny `sacct` query every five minutes and no tokens. A model
that checks pays a turn and context each time.

| Way of waiting, 48-hour job | Model turns | Scheduler queries |
|---|---|---|
| Waiter script that exits when the job ends | 1 | 576 to the accounting database |
| Claude Code Monitor, re-armed at its 30-minute cap [C1] | about 96 | depends on its script |
| Claude Code self-paced `/loop`, at most 1 hour apart [C2] | at least 48 | at least 48 |
| `/loop 5m` | 576 | 576 |
| `sbatch --wait` [S1] | 1 | about 5,400 to the controller |

(Arithmetic from the documented intervals.)

1. **Default, any tool: waiter plus resume.** Run the waiter below in a
   detached terminal (`tmux`). When it exits, its next command resumes the
   agent's session with one prompt. Every tool checked can resume a session by
   ID from a script.
2. **Better, where a finished background command wakes the session: run the
   waiter as that background command.** This holds for Claude Code, OpenCode
   and Antigravity. It does not hold for Codex. In Claude Code, first move the
   session to the background (`/bg`) so that closing the terminal does not end
   it, pin it (`Ctrl+T`), and add a one-shot reminder at the decision time.
3. **Fallback, laptop off: let Slurm act.** Set this up when submitting, not
   later:
   - `--mail-type=END,FAIL,TIME_LIMIT_80` tells the person. The controller
     sends it, so it also covers time limits and node failures.
   - An `afterany` job writes the final state to a file or posts it.
   - `afterok` jobs run any next step that needs no judgement.
   - A job list on disk (host, job ID, purpose, decision time, session ID)
     lets the next session catch up with one `sacct`.

**Always give the wait a decision time.** If a person needs a result by Friday,
"still pending on Wednesday at noon" is an event too. No job event will report
it, so set a one-shot timer for it.

## The waiter

The skill's own script, [`wait-jobs.sh`](../../skills/run-jobs-on-cyfronet-hpc/scripts/wait-jobs.sh),
does the same from the login node, for the reason given in
[D11](../design-rationale.md). The version below runs on the user's machine.

```bash
#!/usr/bin/env bash
# slurm-wait.sh HOST JOBID[,JOBID...] [FROM_STATE]
# Returns when every job has ended or, with FROM_STATE (e.g. PENDING), when any job is no longer in it.
# Exit: 0 all COMPLETED | 1 all ended, not all COMPLETED | 2 left FROM_STATE | 3 UNKNOWN for too long
host=$1 jobs=$2 from=${3:-}
every=${EVERY:-300}            # seconds between checks; keep it >= 60
max_misses=${MAX_MISSES:-72}   # checks in a row without a full answer before asking for help (72 x 5 min = 6 h)
ended='^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|BOOT_FAIL|DEADLINE|PREEMPTED|REVOKED)[ |]'
misses=0
while :; do
  # Only lines shaped like sacct records count: an SSH error, a banner or an empty answer yields none.
  rec=$(ssh -n -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 "$host" \
        "timeout 60 sacct -X -n -P -j $jobs -o State,JobID,ExitCode,Elapsed,End" 2>/dev/null |
        grep -E '^[A-Z_]+( by [^|]*)?\|[0-9]+[^|]*\|[0-9]+:[0-9]+\|')
  full=yes
  for j in ${jobs//,/ }; do grep -qE "^[^|]*\|$j([_+][^|]*)?\|" <<<"$rec" || full=no; done
  if [ $full = yes ]; then
    misses=0
    if ! grep -qvE "$ended" <<<"$rec"; then
      printf 'ENDED\n%s\n' "$rec"
      if grep -qv '^COMPLETED|' <<<"$rec"; then exit 1; else exit 0; fi
    fi
    if [ -n "$from" ] && grep -qv "^$from|" <<<"$rec"; then printf 'CHANGED\n%s\n' "$rec"; exit 2; fi
  else
    misses=$((misses + 1))
    if [ "$misses" -ge "$max_misses" ]; then
      echo "UNKNOWN: $misses checks in a row gave no full answer for $jobs on $host. The jobs may still be running."
      exit 3
    fi
  fi
  sleep "$every"
done
```

Start notice: `slurm-wait.sh HOST 123 PENDING`, then `slurm-wait.sh HOST 123`.

**Tested** against a stand-in for `ssh` on macOS bash 3.2, 13 cases, all
passing: normal end, start, repeated dropped connections, unreachable host,
empty answer, login banner containing "COMPLETED", accounting database down,
cancelled while pending, arrays, an unknown state name, one of two jobs missing,
a longer job ID with the same prefix, and a record cut off mid-line.
`shellcheck` is clean. **Not tested:** a real cluster, a real laptop sleep, and
the hand-over to an agent.

Design choices:

- **Each check is a new SSH connection**, so a dropped one costs one check.
- **Only a complete record counts.** An error or empty answer is "unknown".
- **Unknown for too long also returns** (exit 3). An expired key or a new MFA
  prompt would otherwise leave the agent waiting for ever.
- **It counts failed checks, not hours.** With a clock, the first failed check
  after a long laptop sleep would look like hours of outage.
- **`sacct`, not `squeue`.** The controller forgets finished jobs after
  `MinJobAge`, 300 seconds by default [S2]. FASRC also calls `sacct`
  "nonblocking" and `squeue` "blocking" [P1].
- **`COMPLETED` is not "correct".** It means exit code zero. On waking, the
  agent runs `sacct` once more and checks the output. That second look also
  catches a requeue: `JobRequeue` defaults to 1, so a job can restart from the
  beginning after a node failure or preemption [S2, S3].

Use one waiter for many jobs (`123,124,125`), not one each. It returns when all
have ended, so give a job its own waiter only if its result changes the plan.

### Hand-over (default option)

```bash
JOB=123; RES=$PWD/job-$JOB.result
tmux new-session -d -s "wait-$JOB" \
  "./slurm-wait.sh HOST $JOB > '$RES' 2>&1; <resume command>"
```

| Tool | Resume command (`MSG` = "Job 123: read job-123.result, confirm with sacct, continue the plan") |
|---|---|
| Claude Code | `claude --resume SESSION_ID --bg "MSG"`; ID in `$CLAUDE_CODE_SESSION_ID` [C3, C4] |
| Codex | `codex queue --thread THREAD_ID --resume --message "MSG"`; ID in `$CODEX_THREAD_ID` [X1, X2]. Or `codex exec resume ID "MSG"` [X3] |
| OpenCode | `opencode run --session ID "MSG"`; ID in `$OPENCODE_SESSION_ID` [O1, O2] |
| Antigravity | `agy -p "MSG" --conversation ID` [G1] |
| Gemini CLI | `gemini -r "ID" "MSG"` [G2] |
| Grok Build (was Cursor) | `grok -p "MSG" --resume ID` [K1] |
| Copilot CLI | `copilot -p "MSG" --session-id ID` [H1] |

Put the real ID in the command; the variable may not exist in the new shell.

- **Do not resume a session that is open elsewhere.** Claude Code: "both write
  to one transcript [...] messages from one of them can be missing" [C5].
  `codex queue` avoids this: it starts a turn only when the thread is idle [X4].
- **`codex queue --resume` can fail quietly:** "If Codex can't resume the
  session, it prints a warning and still exits successfully" [X1].
- **Permissions must be settled first.** Nobody is there to approve a prompt.
- **A reboot kills `tmux`.** The job list covers that.

### Cluster-side notifier (fallback)

```bash
sbatch --dependency=afterany:$JOB --job-name=note-$JOB --time=5 --ntasks=1 --output=/dev/null \
  --wrap "sacct -X -n -P -j $JOB -o State,JobID,ExitCode,Elapsed,End > $DIR/$JOB.tmp && mv $DIR/$JOB.tmp $DIR/$JOB.state"
```

Not run on any cluster. It waits in the queue like any job, may need an account
and partition, and may be billed. Its file can be missing because it is still
queued, so a missing file means "unknown", not "running".

## What can wake each tool

| Tool | Finished background command wakes the model? | Other wake-ups | Terminal closed | Laptop asleep | Limits |
|---|---|---|---|---|---|
| **Claude Code**, session in a terminal | **Yes** | Monitor, `/loop`, one-shot reminders, channels, hooks with `asyncRewake`, MCP events (beta) | Ends with the terminal unless moved to the background | Pauses, continues on wake (inference) | No limit on background commands. Monitor 30 min, self-paced wake-up 1 h, recurring tasks 30 days |
| **Claude Code**, background session (`/bg`, `--bg`) | **Yes**, see caveat 1 | Same | Survives | Survives; shutdown stops it | Same |
| **Claude Code** `-p`, SDK, cloud | Yes, while the run lasts | `/loop` wake-ups | Not applicable | Cloud: unaffected | Background commands 10 min (`-p` with a text prompt) or 30 min by default, 2 h at most unless raised |
| **Claude Code** cloud scheduled task | Not applicable | Schedule, HTTPS call (`/fire`), GitHub event. Each starts a **new** session | Survives | Survives | Schedule at least 1 h apart; 30 HTTPS calls/h per task. No local files |
| **Codex CLI** | **No** (source reading, 0.180.0) | `codex queue`; in Persistent mode a sleep of up to 12 h that new input ends early | Not found for the CLI alone; `codex queue --resume` needs the daemon | Not found | One poll of a background command waits 5 min at most |
| **ChatGPT app and web** (Codex) | Not applicable | Desktop schedule; on the web also Gmail, Slack or GitHub events | Web survives | Web survives; desktop needs the machine on | Web cannot use local folders |
| **OpenCode** v2 | **Yes** | Automations (time, interval, cron, MCP event; marked experimental), HTTP API | Server owns sessions and tools, so it should survive (inference) | Pauses (inference) | "no timeout unless one is supplied" |
| **Antigravity CLI** | **Yes** | `/schedule` timer or cron | Not found for the CLI | Not found | None found |
| **Gemini CLI** | Not documented | None found | Resume only | Resume only | For enterprise licences and paid keys |
| **Grok Build CLI** (was Cursor) | Not documented; the agent "collects their output when needed" | Monitors (one notice per line), `/loop`; cloud automations with a private webhook | Cloud survives | Cloud survives | None found |
| **Copilot CLI** | Not checked in depth | `/after`, `/every` for the current session | Not found | Not found | `-p` waits 600 s for background work by default |

Caveats:

1. **Claude Code background sessions and long idle waits.** After an hour idle
   and unattached, "the supervisor can stop the process to free resources". The
   listed exceptions are a running "subagent, workflow, monitor, or MCP task"
   and a pending scheduled task. **A background shell command is not listed.**
   Commands do "carry over to its next process", and 2.1.333 mentions "idle
   background sessions woken by a finished task". The docs never say whether a
   finished command restarts a stopped session [C3, C6]. Pinning keeps the
   process running, and a one-shot reminder counts as pending work. Use both.
2. **Monitor has no unlimited mode from 2.1.271 on.** Watches "always have a
   deadline (at most 30 minutes; 10 in single-prompt `-p` runs)" [C6]. Advice to
   use a persistent Monitor for a long job is out of date.
3. **Claude Code also stops background commands under critical memory pressure**
   when the session has been idle for 30 minutes. A variable turns this off
   [C7].
4. **An exiting command never wakes Codex.** The exit watcher in 0.180.0 only
   emits an end event for display [X5]. Codex's docs say the same of background
   hooks: "Finishing a background hook doesn't start a new turn" [X6]. Use
   `codex queue`.
5. **Cursor is now Grok Build.** Its site says so, and its CLI docs redirect to
   `docs.grok.com` [K2].

### Push into a session, with no polling loop

- **Message relay.** An `afterany` job posts to an ntfy-type service. On the
  laptop, `ntfy subscribe TOPIC COMMAND` runs a command per message [N1]. This
  is true push. It needs outbound HTTPS from the compute node, a third party
  sees the message, and the topic name "is essentially a password" [N2]. The
  server keeps messages 12 hours by default, so a laptop off for a weekend
  misses them [N2].
- **Claude Code channels** push webhooks or chat messages into an open session.
  Research preview: "Events only arrive while the session is open" [C8].
- **Claude Code session socket.** A script can post into its own session through
  `$CLAUDE_CODE_MESSAGING_SOCKET` [C9].
- **Claude cloud task.** The cluster calls `/fire` and a new cloud session
  starts with the laptop off [C10]. It has no local files, and its token must
  sit on the cluster. It suits telling a person, not continuing the work.
- **Mail to event.** Slurm mail to a Gmail account can start a ChatGPT web task,
  which supports "New incoming messages, optionally filtered by sender or
  subject" [X7]. Inference from the two documents; not tried.

## What Slurm offers

| Mechanism | Start | End | Time limit, node failure | Verdict |
|---|---|---|---|---|
| `--mail-type` | BEGIN | END, FAIL | Yes, sent by the controller | Use for the person. Arrives from Ares and Helios; Athena not tried |
| `afterany` job | `after:` | Yes | Yes | Use |
| `sbatch --wait` | No | Yes | Yes | Avoid for long jobs |
| Marker written by the job script | First line is reliable | Last line is not | **Missed** | Start and progress only |
| `strigger` | No job-start trigger | `--fini` | `--time`, `--down` | Administrators only on the Cyfronet clusters |
| `scrontab` | Polling | Polling | Polling | Disabled on the Cyfronet clusters |
| `swait` (Slurm 26.11) | No | Job steps only | No | Wrong tool |

- **`sbatch --wait` is a polling loop.** It sleeps 2, 8, then 32 seconds and
  asks the controller each time (with the default `MinJobAge`). The code is the
  same in 23.11, 24.11, 25.05, 25.11 and 26.05 [S1]. That is faster than FASRC's
  "absolute cutoff" of once a minute for controller queries [P1].
- **`sbatch --wait` can report success for a job it lost.** If the controller no
  longer knows the job, the loop prints "no longer found and exit code not
  found" and returns the initial value, 0 [S1]. This needs a gap longer than
  `MinJobAge` between two answers, so it is rare but silent.
- **It also ties the wait to one SSH connection** and cannot attach to a job
  submitted earlier.
- **FAIL mail covers more than failures of the program.** The source sends it
  for every state from FAILED upwards: TIMEOUT, NODE_FAIL, BOOT_FAIL, DEADLINE,
  OUT_OF_MEMORY, and PREEMPTED without a requeue. **A cancelled job sends only
  END mail**, so ask for both [S4].
- **Arrays:** mail covers "a job array as a whole" unless ARRAY_TASKS is
  set [S3].
- **`strigger`:** "This command can only set triggers if run by the user
  SlurmUser unless SlurmUser is configured as user root" [S5]. The source
  rejects everyone else [S6]. The Cyfronet clusters run `SlurmUser=slurm`.
- **Why a job cannot report its own death.** At the time limit each task gets
  "SIGTERM followed by SIGKILL" [S3], 30 seconds apart by default [S2]. After a
  node failure nothing of the script runs. A `trap` helps with the first only.
- **`afterok` never fires after a failure:** "the dependent job will never be
  run" [S3]. Pair it with `afterany` or `afternotok`.

## Polling norms

| Source | Rule |
|---|---|
| SchedMD, `sacct` and `squeue` man pages [S7, S8] | "Do not run sacct or other Slurm client commands that send remote procedure calls to slurmdbd from loops in shell scripts or other programs." |
| Harvard FASRC [P1] | `squeue`, `showq`, `scontrol`: "once every 10 minutes or so with an absolute cutoff at once every minute". `sacct`: "a cadence of once per minute". "FASRC reserves the right to ban users who tax the scheduler with queries." |
| NERSC [P2, P3] | "an aggregate of 1 - 2 times / minutes" over all of a user's jobs; "If you need to get the information from squeue, you can switch to sacct." `watch` at 1 minute at the fastest |
| Cirrus, EPCC [P4] | "Minimum polling interval from scripts: 60 seconds." Disruptive polling "may result in account suspension" |
| TACC [P5] | "once every few minutes rather than several times a second" |

**SchedMD's wording forbids any loop, the waiter above included.** Every centre
in the table accepts a slow one. Five minutes with `sacct` is inside all their
numbers. Use ten minutes for multi-day jobs. No published interval was found for
the Cyfronet clusters.

**Agents break these norms in practice.** *AgentTax* (Harvard, 14 December
2026) measured one cluster for 26 days: "the median Claude Code user polls Slurm
every 15 seconds, whereas the median human polls every 3.3 minutes", with 44
seconds for Codex. It also found that a `squeue` query for several job IDs
copies the controller's whole job table [A1].

## What existing tools do

- **`run-skills`** has the most careful waiter. `rsk wait` runs in the
  background, 60 s by default, backing off to 600 s. "A failed read is
  UNOBSERVABLE, never "ended"" [T1].
- **`WenzhuoXu/slurm-mcp`**: `wait_for_events` blocks, and Claude Code moves it
  to the background. Events stay until acknowledged, so one that arrives "while
  your laptop is shut is replayed rather than lost" [T2].
- **`Charlie-Z-work/slurm-mcp-server`**: polls every 30 s. A watch expires only
  after successful queries stop listing the job. It never retries a login in the
  background, because on MFA clusters each try counts as a failed login [T3].
- **`dongwookim-ml/slurm-mcp`**: watchers "are lost if the server
  restarts" [T4].
- **LLNL MADA**: "Bounded Status Waiting" with interval and timeout [T5].
- **Awaitless**: job state survives client disconnects, and "a client-side wait
  timeout is not a workload failure" [T6].
- **slurmkit**: Slack, Discord, webhook or shell command when jobs end [T7].
- **HPC Navigator** (1 December 2026): a program polls the scheduler, and a
  reporter inside each job writes progress to project storage [A2].
- **Papers agree on suspend and resume.** Diamond Agent resumes "only when a
  result or decision-relevant event is available" [A3]. ATLAS "pauses its
  execution after submitting" and an orchestrator resumes it [A4]. Sochat and
  Milroy gave agents event subscriptions, and they "more often chose to call an
  explicit sleep function" [A5]. **So the skill must prescribe one way to wait
  and forbid sleeping and re-checking.**

## Gaps

1. No end-to-end test: waiter, real cluster, closed lid, resumed agent.
2. Claude Code: whether a finished command restarts a background session whose
   process was stopped for idleness. Testable without a cluster using
   `sleep 7200` in an unpinned background session.
3. Codex: "no wake" rests on the source code of the exit watcher and the hook
   docs. No official sentence about background terminals was found.
4. OpenCode: whether a background command survives a restart of its server.
5. Antigravity, Grok Build and Copilot: behaviour when the terminal closes or
   the laptop sleeps.
6. Mail delivery and outbound HTTPS from compute nodes on Athena, and billing of
   a tiny `afterany` job on the Cyfronet clusters.
7. The rules of Princeton, Maryland and CSC are not covered; their pages were not
   accessible. Maryland may ask for about 300 s (search summary only,
   unverified).
8. No study measures whether a waiter reduces agents' scheduler load.

## Sources

All accessed 2026-12-28.

**Claude Code** (version 2.1.358)

- [C1] [Tools reference](https://code.claude.com/docs/en/tools-reference):
  "Every watch Claude starts has a deadline: 5 minutes by default, at most 30
  minutes"; "A local session you work in from a terminal, the desktop app, or
  the VS Code extension has no time limit on background commands."
- [C2] [Run prompts on a schedule](https://code.claude.com/docs/en/scheduled-tasks):
  "it picks a delay between one minute and one hour"; "Closing the terminal or
  letting the session exit stops them firing"; on resume it "doesn't restart
  the background Bash commands and monitors".
- [C3] [Agent view](https://code.claude.com/docs/en/agent-view): "Sessions are
  also preserved when your machine sleeps. [...] Shutting down still stops
  running sessions"; the supervisor rules in caveat 1; `--resume ID --bg`.
- [C4] [Environment variables](https://code.claude.com/docs/en/env-vars).
- [C5] [Manage sessions](https://code.claude.com/docs/en/sessions).
- [C6] [Changelog](https://code.claude.com/docs/en/changelog), 2.1.271, 2.1.333.
- [C7] [Interactive mode](https://code.claude.com/docs/en/interactive-mode).
- [C8] [Channels](https://code.claude.com/docs/en/channels). MCP events:
  [MCP](https://code.claude.com/docs/en/mcp), "public beta", 2.1.345 or later.
- [C9] [Cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging).
- [C10] [Cloud scheduled tasks](https://code.claude.com/docs/en/routines).
- Also used: [headless](https://code.claude.com/docs/en/headless) and
  [hooks](https://code.claude.com/docs/en/hooks) ("An `asyncRewake` hook that
  exits with code 2 wakes an idle session immediately").

**Codex** (0.180.0, 2026-12-23)

- [X1] [Developer commands](https://learn.chatgpt.com/docs/developer-commands).
  `--resume` was added in 0.166.0
  ([changelog](https://learn.chatgpt.com/docs/changelog)).
- [X2] [shell_environment.rs](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/protocol/src/shell_environment.rs).
- [X3] [Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode).
- [X4] [queue/src/service.rs](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/ext/queue/src/service.rs):
  "Starts the selected queued message only when its thread is idle."
- [X5] [async_watcher.rs](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/unified_exec/async_watcher.rs).
  Sleep: [sleep.rs](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/tools/handlers/sleep.rs),
  "The sleep ends early when new input arrives for the active turn."
- [X6] [Hooks](https://learn.chatgpt.com/docs/hooks).
- [X7] [Scheduled tasks](https://learn.chatgpt.com/docs/automations). Poll
  window: [configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference).

**Other tools**

- [O1] [OpenCode commands](https://opencode.ai/docs/cli/commands/).
- [O2] [OpenCode tools](https://opencode.ai/docs/tools/): "Background calls
  return immediately and notify the session when they finish; they have no
  timeout unless one is supplied."
  [shell.ts](https://github.com/anomalyco/opencode/blob/dev/packages/core/src/tool/plugin/shell.ts)
  gives the session ID variable. Server:
  [CLI intro](https://opencode.ai/docs/cli/). Automations:
  [automation.md](https://github.com/anomalyco/opencode/blob/dev/packages/core/src/plugin/skill/opencode/api/automation.md).
- [G1] [Antigravity headless mode](https://antigravity.google/docs/cli/headless/);
  [`/schedule`](https://antigravity.google/docs/commands/schedule/): "that
  message itself wakes the agent"; [changelog](https://antigravity.google/docs/changelog/).
- [G2] [Gemini CLI documentation](https://geminicli.com/llms.txt);
  [README](https://github.com/google-gemini/gemini-cli) for its status.
- [K1] [Grok Build headless](https://docs.grok.com/build/cli/headless-scripting);
  [background tasks](https://docs.grok.com/build/features/background-tasks);
  [automations](https://docs.grok.com/build/agents-window/cloud-agent/automations).
- [K2] [Cursor changelog](https://cursor.com/changelog): "Cursor is now Grok
  Build".
- [H1] [Copilot CLI reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference).
- [N1] [ntfy CLI](https://docs.ntfy.sh/subscribe/cli/).
  [N2] [ntfy publishing](https://docs.ntfy.sh/publish/).

**Slurm** (man pages describe 26.11)

- [S1] [sbatch.c, 23.11](https://github.com/SchedMD/slurm/blob/slurm-23.11/src/sbatch/sbatch.c),
  `_job_wait` and `MAX_WAIT_SLEEP_TIME 32`; the code is the same in the other branches.
- [S2] [slurm.conf](https://slurm.schedmd.com/slurm.conf.html): MinJobAge "The
  default value is 300 seconds"; KillWait "The default value is 30 seconds".
- [S3] [sbatch](https://slurm.schedmd.com/sbatch.html).
- [S4] [job_mgr.c, 23.11](https://github.com/SchedMD/slurm/blob/slurm-23.11/src/slurmctld/job_mgr.c),
  `job_completion_logger`; state order in
  [slurm.h](https://github.com/SchedMD/slurm/blob/slurm-23.11/slurm/slurm.h).
- [S5] [strigger](https://slurm.schedmd.com/strigger.html).
  [S6] [trigger_mgr.c, 23.11](https://github.com/SchedMD/slurm/blob/slurm-23.11/src/slurmctld/trigger_mgr.c).
- [S7] [sacct](https://slurm.schedmd.com/sacct.html).
  [S8] [squeue](https://slurm.schedmd.com/squeue.html). Also
  [job state codes](https://slurm.schedmd.com/job_state_codes.html),
  [scrontab](https://slurm.schedmd.com/scrontab.html),
  [swait](https://slurm.schedmd.com/swait.html).
- SSH options in the waiter: [ssh_config](https://man.openbsd.org/ssh_config).

**Centres**

- [P1] [FASRC responsibilities](https://docs.rc.fas.harvard.edu/kb/responsibilities/).
- [P2] [NERSC best practices](https://docs.nersc.gov/jobs/best-practices/).
  [P3] [NERSC monitoring](https://docs.nersc.gov/jobs/monitoring/).
- [P4] [Cirrus Slurm skill](https://skills.cirrus.ac.uk/site/plugins/cirrus/skills/slurm/SKILL.html).
- [P5] [TACC good conduct](https://docs.tacc.utexas.edu/basics/conduct/).

**Agent tools and papers**

- [T1] [run-skills](https://github.com/NAIVlab/run-skills),
  [wait.py](https://github.com/NAIVlab/run-skills/blob/main/src/remote_run/wait.py).
- [T2] [WenzhuoXu/slurm-mcp](https://github.com/WenzhuoXu/slurm-mcp).
  [T3] [Charlie-Z-work/slurm-mcp-server](https://github.com/Charlie-Z-work/slurm-mcp-server).
  [T4] [dongwookim-ml/slurm-mcp](https://github.com/dongwookim-ml/slurm-mcp).
- [T5] [MADA Slurm server](https://software.llnl.gov/mada-tools/latest/user_guide/supported_servers/scheduler/slurm/).
  [T6] [Awaitless](https://github.com/xpluspro/Awaitless).
  [T7] [slurmkit](https://github.com/Awni00/slurmkit).
- [A1] Marthen et al., [AgentTax](https://arxiv.org/abs/2612.22614), 2026-12-14.
- [A2] Haan, [HPC Navigator](https://arxiv.org/abs/2612.00960), 2026-12-01.
- [A3] Xie et al., [Diamond Agent](https://arxiv.org/abs/2609.06181).
- [A4] [ATLAS](https://arxiv.org/abs/2605.14154).
- [A5] Sochat and Milroy, [Descriptive Execution of HPC Applications and Workflows](https://arxiv.org/abs/2607.10081).
