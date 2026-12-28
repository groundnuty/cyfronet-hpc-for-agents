# Skills in the wild, late 2026

How public skill repositories structure their skills, measured from the files. Written to inform a small skill that teaches one autonomous agent to run its own Slurm work.

**In short.** The stronger repositories are short where the model is already competent, read changing facts through a script or command, test the skill against a baseline, and say which actions the agent may take alone. HPC skills are good at site traps and weak at the two things an unattended agent needs most: a clear rule on submitting and cancelling, and a way to wait for a job that reports how it ended. The three sources worth copying from are CSCS, the NSCC agent and ALCF's job cards.

**Method.** I shallow-cloned the repositories on 2026-12-28 and counted words, scripts and evals mechanically. I read the main job-related skill file of each HPC repository, except that CLIP's, LBL's and SeaWulf's were read in part. No cloned code was run. GitHub links are pinned to the commit I read. Every link was accessed 2026-12-28; the date is also in each link's title at the end of this file. Stars and last-commit dates come from the GitHub API on the same day. Eighteen repositories have full records; sixteen more were opened for specific questions. MCP-server bundles are left out, except RIKEN's, whose skill text is read without its server.

## Patterns that should shape our design

### 1. Say only what differs from what the model already knows

CSCS opens its orientation skill with the rule: "Your knowledge of Linux, Slurm, MPI and containers applies. This file lists only where Alps differs from what you would expect" ([cscs-alps][cscs-alps], 854 words). The Agent Skills guide gives the same test: "Would the agent get this wrong without this instruction?" If not, cut it ([best practices][as-best]).

There is a measurement behind this. UC Davis ran its skill against a baseline, and the job-debugging eval scored 9/9 both ways, because `sacct` and the job epilogue already print the cause ([BENCHMARKS.md][ucd-nondisc]). In its second round only one of three added rules changed behaviour: the one bounding `find` on shared storage ([same file][ucd-oneof]). Each cell was one run, so treat this as a strong hint.

Generic `sbatch`, array and dependency tutorials are the bulk of the [Isambard][isa-slurm] and [Cirrus][cir-slurm] Slurm skills. We can leave that out.

### 2. Read limits live, through one read-only script

Hard-coded limits are already wrong in published centre skills:

- Cirrus's Slurm skill says "Max walltime on all systems: **24 hours**" ([line 53][cir-24h]). Its general skill says 2 days, or 4 with the `long` QoS ([line 88][cir-2d]). The centre's documentation gives 48 hours for `standard` and 4 days for `long` ([batch guide][cir-docs]). The Cirrus repository says it draws heavily on Isambard's, whose Slurm skill gives 24 hours for Isambard.
- CSCS found that its own hand-written table said `debug` jobs could use 2 nodes while `scontrol` reported 10. "Nobody noticed, because nothing checked the table against the system" ([probes README][cscs-probe-readme]).

Four designs avoid this:

- **A probe script.** CSCS's [`probe.sh`][cscs-probe-sh] is read-only, submits nothing, takes about a second and prints JSON; the skill maps each question to a probe and a field ([cscs-cluster-probes][cscs-probes]). UC Davis ([cluster-context.sh][ucd-ctx]), WCSS ([discover.sh][wcss-discover]) and SeaWulf ([cluster-facts.sh][sw-facts]) do the same with less.
- **Commands instead of values.** ALCF: "Queue names and limits are intentionally not copied here; the target system is authoritative" ([qstat card][alcf-qstat]). The Alliance skill is headed "discover first, never hardcode" ([alliance-slurm][drac-slurm]). NVIDIA's "ships no cluster's names or limits" ([tao-run-on-slurm][nv-ships]).
- **A stated precedence.** LBL: if the cluster disagrees with the docs, "trust the live output" and tell the user ([line 105][lbl-live]). Vendor CLI skills say the same of `--help`: [Runpod][rp-help], [gcloud][gcloud].
- **Unknown means unknown.** Purdue generates its files from a data model and leaves unconfirmed values null, so the template tells the agent to check live ([GENERATED.md][pur-gen]).

Some facts have no command: purge periods, billing rules, what a partition is for. CSCS keeps those hand-written on purpose ([probes README][cscs-probe-readme]). For us they are candidates for a docs link.

### 3. Give the agent one blocking wait command, run in the background

Most HPC skills say how *not* to poll and stop there: at least 60 seconds ([Isambard][isa-slurm]), at most every 5 minutes ([ALCF][alcf-etq]), every few minutes at most ([CLIP][clip-next]). The skills built for unattended work do more:

- **NSCC agent**: `nscc.sh wait <jobid>` blocks and exits 0 for success, 1 for failure, 2 for a lost connection. The skill tells the agent to start it as a background command, because "You are woken when it exits" ([SKILL.md][nscc-wait], [script][nscc-sh]).
- **Compute vendors**: "Never poll with `sleep` + `sky queue`" ([SkyPilot][sky-poll]); "use `--wait`, don't hand-roll a poll loop" ([Runpod][rp-wait]).
- **University of Alberta and UC Davis**: prefer `sbatch --wait` or a dependency ([Alberta policy][drac-policy], [UC Davis][ucd-wait]).
- **hpc-experiments**: a supervisor process watches the sweep and calls the model only when something needs judgment ([README][hx-who]).

The exit status must separate "finished" from "could not see". ALCF's sample loop, `while qstat $JOBID ...; do sleep 300; done` ([etiquette][alcf-etq]), and SeaWulf's `while squeue ... | grep -q .` ([rule 7][sw-rules]) both end when the query itself fails, so an outage looks like a finished job. That is my reading of the code; I did not run it. NAIVlab reserves an exit code for "no answer (state unknown)" ([remote-run][naiv]).

No repository tests waiting over a queue of one to three days. `sbatch --wait` would hold a process open that long, so for us it suits short jobs only (my inference).

### 4. State autonomy by class of action

The centres disagree, so our skill has to state its own rule. No HPC skill here wants approval for read-only queries, except Isambard's, where the user runs everything. The differences are in submitting and cancelling (second table below). Three forms are worth borrowing:

- **Tiers with a machine check.** k8s-skills sorts every command into run freely, ask first, or never run, and CI checks each against an allow-list ([README][k8s-tiers]).
- **Approval by size.** Alberta asks before "Submitting large jobs -- many GPUs or nodes, long walltime, or big arrays"; smaller jobs just run ([policy][drac-policy]).
- **Approval by consequence.** The NSCC agent fixes and resubmits by itself, and asks only "if the fix changes the experiment itself (model, data, hyper-parameters) or costs much more GPU time" ([line 63][nscc-fix]).

For an autonomous agent the third fits best. WCSS adds two ownership rules: never cancel a job you did not submit ([monitoring page][wcss-mon]), and charging a different account is a human decision ([SKILL.md][wcss-acct]).

### 5. Treat a silent submission as unknown, never as failed

At least four repositories state this rule. ALCF: "**No job ID** means you must not assume submission succeeded"; look for an existing job before retrying ([qsub card][alcf-qsub]). NVIDIA: an empty `sbatch --parsable` reply or an SSH disconnect is ambiguous, so "reconcile by exact job name, never submit blindly" ([line 386][nv-ambig]). SeaWulf: `sbatch` never runs twice; check `squeue --me` first ([rule 6][sw-rules]). NAIVlab blocks the run until its status is settled ([remote-run][naiv]).

The mirror rule is that a finished job is not a successful one: check the exit status, the logs and the expected files ([ALCF][alcf-qstat], [plgrid-run][plg]).

### 6. Keep the entry file short and route by task

The specification recommends under 500 lines and 5,000 tokens for `SKILL.md` ([spec][as-spec]). Single-purpose skills here mostly run from 1,250 to 1,600 words. The files closest to our aim are shorter: 425 words (NERSC), 386 (plgrid-run), 493 to 524 (the ALCF job cards), 854 (cscs-alps).

WCSS routes well: a "You want / Use, in this order" table, with "Read only what the row names" ([SKILL.md][wcss-route]). Isambard's authoring rule keeps parts from drifting: each fact lives in one skill, and others link to it without repeating numbers ([skills-agent.md][isa-onefact]).

### 7. Phrase rules as what to do

Superpowers tested wordings head to head. Where the output's shape was the problem, prohibitions produced more of the unwanted content than a recipe did, and trended worse than no guidance ([writing-skills][sp-prohibit]). Hard safety limits are a different case, and the HPC skills rightly state those as prohibitions.

## Where evals live

I counted a repository as having evals if it holds prompts with expected agent behaviour. Unit tests of scripts and text checks do not count.

| Location | Count | Repositories |
|---|---|---|
| Inside the skill folder | 7 | [NVIDIA][nv-repo] (all 552 skill folders), [Isambard][isa-evals] (17 of 17), [Runpod][rp-repo] (11 of 18), [OpenAI][oa-repo] (4 of 44), [SkyPilot][sky-evals], [UC Davis][ucd-repo], [WCSS][wcss-evals] (the repository root is the skill folder) |
| Elsewhere in the repository | 5 | [CLIP][clip-agents] and [SeaWulf][sw-repo] (`evals/` at the plugin root), [k8s-skills][k8s-repo] (`tests/`), [addyosmani/agent-skills][addy] (`evals/`), [gt-hive][gt-repo] (`evals/triggers/`, prompt lists checked by hand) |
| A separate repository | 3 | [superpowers][sp-evals] (public), [Azure][az-repo] (in the upstream repository it is synced from), [HashiCorp][hc-agents] (private; public fixtures are forbidden) |
| None published | 19 | anthropics/skills, Google, Cloudflare, Supabase, Hugging Face, AWS, Cirrus, CSCS, ALCF, NERSC, LBL, Purdue, RIKEN, DRAC, Yale, NAIVlab, hpc-experiments, NSCC agent, plgrid-run |

Total: 34 repositories. AWS says its skills had "thorough end-to-end evaluations" but publishes none that I could find ([README][aws-readme]). CSCS and ALCF test their scripts and text, not agent behaviour.

**For us** (my inference): `evals/` at the plugin root, beside the skill folder, works with `claude plugin eval` and keeps cases out of the folder the agent reads.

**The tools explain the split.** The specification's guide ([evaluating skills][as-eval]) and Anthropic's skill-creator ([line 145][sc-145]) put `evals/evals.json` inside the skill directory; Anthropic's packager then strips a root `evals/` from the shipped package ([package_skill.py][sc-pack]). `claude plugin eval` instead looks for `evals/` at the plugin root, accepts another path, and hides the case files from the agent under test ([plugin evals][cc-evals]). UC Davis shows why hiding matters: a baseline agent read the assertion list from its own run directory ([BENCHMARKS.md][ucd-leak]).

**Having evals is weak evidence by itself.**

- NVIDIA's Slurm skill carries a "PASS" that rests on one task, run once, which asks the agent to read the skill and outline its steps ([BENCHMARK.md][nv-bench], [evals.json][nv-evals]).
- Runpod says of its eval files: "They are not executed" ([AGENTS.md][rp-notrun]).
- SkyPilot's evals still expect `sky api status` ([evals.json][sky-evals]), while the skill now says `sky api info` ([SKILL.md][sky-info]).

The best practice I found is WCSS's: paste real `sacct` output into the prompt so no cluster is needed, score against a no-skill baseline, and "Write the expectations about behaviour, never about today's numbers" ([evals README][wcss-evalrule]). It reports gains of +0.20 to +1.00 on nine of ten cases, at three runs each ([README][wcss-results]), and treats differences under about 0.2 as noise. Isambard derives its expectations from the docs rather than the skill, "so a case fails when the skill has drifted" ([evals.json][isa-evals]).

## Comparison

### Size and packaging

Words are whitespace-separated, front matter included. "With references" is all Markdown shipped with the skills. Scripts are those shipped inside the skill folders.

| Repository | Stars | Last commit | Skills | `SKILL.md` words: median (range) | With references | Scripts; job templates | Install |
|---|---|---|---|---|---|---|---|
| [anthropics/skills][an-repo] | 212,826 | 2026-12-22 | 19 | 1,384 (211–16,298) | 386,216 | 79; none | plugin marketplace |
| [obra/superpowers][sp-repo] | 344,558 | 2026-12-12 | 15 | 1,456 (366–3,256) | 54,616 | 6; none | plugin marketplaces |
| [NVIDIA/skills][nv-repo] | 4,644 | 2026-12-21 | 552 | 1,585 (206–8,887) | not totalled; Slurm skill 2,724 + 5,198 | not counted | `npx skills`, plugins |
| [SkyPilot][sky-repo] | 11,016 | 2026-12-25 | 1 | 3,562 | 41,788 | none; none | plugin marketplace |
| [k8s-skills][k8s-repo] | 44 | 2026-12-26 | 31 | 1,476 (1,169–2,692) | 90,489 | none; none | `npx skills`, plugin |
| [Isambard][isa-repo] | 19 | 2026-12-23 | 17 | 1,561 (957–2,432) | 32,027 | none; none | plugin marketplace |
| [Cirrus][cir-repo] | 0 | 2026-10-13 | 6 | 628 (348–1,394) | 6,524 | none; none | plugin marketplace by URL |
| [CSCS][cscs-repo] (docs repository) | 41 | 2026-12-16 | 5 | 2,623 (854–3,436) | 14,210 | 7; none | archives with SHA-256 from the [docs site][cscs-agents] |
| [ALCF][alcf-repo] | 6 | 2026-12-24 | 24 cards, one named `SKILL.md` | 891 (421–2,287) | 22,820 | 1; none | none: agent reads `skills.yaml`, fetches cards |
| [NERSC][nersc-repo] | 12 | 2026-08-22 | 0; one context file | 425 | 425 | none; none | copy into `~/.claude/CLAUDE.md` or the Codex equivalent |
| [LBL][lbl-repo] (docs repository) | 5 | 2026-12-09 | 1 | 2,102 | 2,102, then live docs pages | none; none | plugin marketplace |
| [Purdue RCAC][pur-repo] (docs repository) | 5 | 2026-12-19 | 0; context files for 5 clusters | 1,669 (Gilbreth `AGENTS.md`) | 1,669 | none; none | preinstalled in `/etc/agents.d` |
| [RIKEN R-CCS][rk-repo] | 9 | 2026-12-04 | 40 | 737 (378–5,793) | 65,109 | 39, mostly server code; none | plugin marketplace; facility skills need its MCP server |
| [CLIP, Vienna][clip-repo] | 1 | 2026-12-14 | 14 | 1,916 (790–2,932) | 24,207 | 1; none | plugin marketplace |
| [DRAC / U. Alberta][drac-repo] | 2 | 2026-12-04 | 6 site + 10 community | 1,115 (146–1,546), site skills | 6,016 | none; none | `gh skill install`, or deployed under `/etc` |
| [UC Davis][ucd-repo] | 2 | 2026-10-19 | 1 | 1,581 | 6,972 | 3; none | `git clone` ([README][ucd-readme]) |
| [WCSS][wcss-repo] | 8 | 2026-09-21 | 1 | 1,269 | 15,307 | 14; 7 | `git clone` into the skills folder |
| [NSCC agent][nscc-repo] | 3 | 2026-10-24 | 1 | 1,429 | 3,393 | 1; none | plugin marketplace, `install.sh` |

### Behaviour that matters to an autonomous agent

"No approval asked" means the text tells the agent itself to act; "not stated" means it explains the command without saying who decides. "Limits / lookups" is a rough pattern count in the named job file: quantities such as "24 hours" or "16 cores" outside code blocks, against mentions of live lookup commands.

| Repository | Limits / lookups | Submit | Cancel | Waiting for long jobs | Evals |
|---|---|---|---|---|---|
| anthropics/skills | not applicable | not applicable | not applicable | not applicable | none published for its own skills |
| superpowers | not applicable | not applicable | not applicable | not applicable | separate repository |
| NVIDIA (Slurm skill) | names and limits come from the user or `sinfo` | no approval asked | no approval asked | keeps polling in the chat until the job ends | inside; one shallow case |
| SkyPilot | read by CLI | no approval asked | no approval asked | block on the log command | inside, partly stale |
| k8s-skills | read by `kubectl` | changes: ask first | destructive: never | not applicable | `tests/`, 95 scenarios on a test cluster |
| Isambard | 12 / 5 | [user reviews and runs everything][isa-noexec] | same | 60 s minimum; dependencies | inside, 101 cases |
| Cirrus | 1 / 5, more in code comments | not stated | not stated | 60 s minimum | none |
| CSCS probes | 3 / 8 | never submits | leaves it to the user | explains waits; no completion wait | none (script tests) |
| ALCF qstat, qsub | 0 / 11, 0 / 10 | no approval asked; test small first | not stated | one loop, 5 minutes | none (text tests) |
| NERSC | 0 / 0, links to docs | [explicit approval][nersc-md] | explicit approval | not covered | none |
| LBL | 1 / 5 | not stated | not stated | not covered | none |
| Purdue Gilbreth | 18 / 14 | no approval asked; `--time` required | [confirm bulk cancels and jobs not your own][pur-agents] | not covered | none |
| RIKEN HOKUSAI | 8 / 4 | [show the spec first][rk-submit] unless told to run | confirm | "call `get_job_status` again after a pause" | none |
| CLIP queue skill | 21 / 14 | not stated | never cancel and resubmit unchanged | every few minutes at most; dependencies | plugin root, 25 cases |
| DRAC / Alberta | 7 / 22 | ask only if large | [allowed in managed settings][drac-settings] | `sbatch --wait`, dependency, mail | none |
| UC Davis | 13 / 12 | no approval asked | not stated | `srun` or `sbatch --wait` | inside, 4 cases, results published |
| WCSS | 6 / 8 | no approval asked; preflight first; account change is human | own jobs only | watch the pending reason; mail | inside, 17 cases, results published |
| NSCC agent | 12 / 2 | no approval asked, resubmits too | own job, after editing its script | background `wait` with exit codes | none |

## What the HPC skills do well and badly for an autonomous agent

**Well**

- They carry the site traps a model cannot guess. WCSS's best example: `sbatch --test-only` accepts a job the grant cannot afford, which then waits forever, so [`preflight.sh`][wcss-preflight] does the arithmetic itself.
- They read state before acting, and the better ones tell the agent which field answers which question ([CSCS][cscs-probes]).
- They warn that `--test-only` start times are not wait estimates. UC Davis got the same time for 1 and 48 CPUs on a partition with 1,551 idle CPUs ([BENCHMARKS.md][ucd-testonly]).

**Badly**

- Most assume a person is present: "ask the user", "tell the user". NERSC's and Isambard's texts have a person approve or run every job, so they cannot be reused for our reader.
- Five of the thirteen (Cirrus, ALCF, LBL, CLIP, UC Davis) leave submitting or cancelling unstated, so the agent has to guess.
- Waiting is mostly etiquette. Of the thirteen, only UC Davis, Alberta and the NSCC agent name a blocking wait, and only NSCC's separates a failed job from a lost connection.
- Generic Slurm teaching and copied limits take the space that site facts need.
- None reports compute saved. The published gains measure answers.

## Worth copying from

1. **CSCS**, for the probe design and the scope sentence: [`cscs-cluster-probes/SKILL.md`][cscs-probes] (question-to-probe table and "Reading the output"), [`probes/probe.sh`][cscs-probe-sh], [`cscs-alps/SKILL.md`][cscs-alps]. Licence CC0-1.0. The skill is 2,623 words because it explains fair share to users; we need its table, not its length.
2. **NSCC agent**, for the unattended loop: [`SKILL.md`, section 3][nscc-loop] and [`nscc.sh`, `wait`][nscc-sh]. MIT. It drives PBS, so the status query must be rewritten for `sacct`, and its rules hard-code queue limits.
3. **ALCF job cards**, for form and tone: [`jobs/qstat.md`][alcf-qstat] and [`jobs/qsub.md`][alcf-qsub]. About 500 words each, no limits, a "verified on" note. The repository has no licence file, so copy the structure and not the text.

Single ideas to take: WCSS's [`preflight.sh`][wcss-preflight] affordability check and [eval rules][wcss-evalrule] (MIT), and the k8s-skills [tier table][k8s-tiers] (Apache-2.0).

## Notes per repository

**General**

- **anthropics/skills.** Mostly document and design skills; nothing here runs jobs on a remote system. Relevant for skill-creator, which sets the in-folder eval convention.
- **obra/superpowers.** Process skills. Requires before-and-after eval results for skill changes and keeps the harness in [another repository][sp-evals] ([AGENTS.md][sp-agents]). A test holds every `SKILL.md` under 20,000 bytes ([script][sp-size]).
- **NVIDIA/skills.** The [Slurm skill][nv-ships] is the closest match in a large vendor repository: it submits, retries infrastructure failures and cancels without asking, and stays attached until the job ends. It is long, tied to NVIDIA's TAO toolkit, and polls inside the conversation.
- **SkyPilot.** The largest single skill here. Its CLI, YAML and SDK references are [generated from source][sky-gen], which keeps them current at the price of 38,000 words.
- **k8s-skills.** Few stars, the most thorough testing here. Every scenario breaks a test cluster on purpose and lists acceptable and wrong answers ([example][k8s-oom]).

**HPC centres**

- **Isambard.** Grew from 9 skills in November to 17, and gained evals (the Slurm file first appears on 2026-12-08). The authoring rules prefer commands over values ([AGENTS.md][isa-agents]), yet the Slurm skill still carries a [table of limits][isa-table].
- **Cirrus.** Adapted from Isambard's; unchanged since October. Shows how copied numbers go wrong.
- **CSCS.** The separate skills repository was [archived][cscs-old] in December; the skills live beside the documentation, so both change in one review ([publishing page][cscs-publish]). A smoke test must pass before a skill is published.
- **ALCF.** PBS, not Slurm. Each card has a `last_verified` month and is flagged after 180 days; 9 of 24 are flagged now ([INDEX.md][alcf-index]).
- **NERSC.** One page of rules with links. A promised `perlmutter-compute` skill is not published yet ([README][nersc-readme]).
- **LBL.** A map from topics to raw documentation pages: the purest "point to the docs" design. The live section is short. The centre's separate [`AGENTS.md` text][lbl-agents] still hard-codes 100 jobs per user.
- **Purdue RCAC.** The same six files per cluster, generated from one data model. Good on ["Ground yourself before acting"][pur-ground]; the partition table is hard-coded.
- **RIKEN R-CCS.** Clear submit and monitor text, but every step calls its MCP server, so little transfers.
- **CLIP (Vienna BioCenter).** Nine cluster skills. [cbe-queue][clip-queue] says to read weights and limits live, then prints dated values as a reading guide.
- **DRAC / University of Alberta.** The [site policy file][drac-policy] is short and suits an agent that works alone. Guardrails also exist as [harness settings][drac-settings].
- **UC Davis.** Official centre skill with the most candid [benchmark notes][ucd-repo-bench]. Its text claims to supersede any user skill, which is worth noticing if skills are ever combined.

**Individuals**

- **WCSS.** Unchanged since 2026-09-21. Every fact has a claim ID that [`verify.sh`][wcss-verify] re-checks. At 15,307 words with references it is larger than we want.
- **NSCC agent.** The only one that names the job as "submit, wait, read logs, catch failures, fix, resubmit, report".

**Opened for specific questions**

- [`ofurman/plgrid-skill`][plg]: new to us, for Helios and Athena. 386 words, no bundled tools; says to inspect `hpc-grants` and `hpc-fs` before trusting a written value.
- [`NAIVlab/run-skills`][naiv]: records what the user has approved and checks each launch against it. The idea is good; the skill is 3,379 dense words.
- [`hpc-experiments`][hx-slurm]: "Transport ≠ failure"; a plan must be approved once, then a supervisor runs it.

## Gaps

- No repository measures compute saved, queue time lost, or unattended operation over multi-day queues.
- The word counts and the limits/lookups counts are mechanical. Use them to rank, not as exact figures.
- "None published" means I found no eval files in the public repository; private ones may exist.
- Purdue's deployed `/etc/agents.d` was not seen, only the generated source.
- Clemson documents two Palmetto skills that ask before submitting or cancelling ([page][clemson]); I found no public source for them.
- Four web searches surfaced no skills from LUMI, TACC, NCSA, SDSC, Jülich or CINECA. That is weak evidence of absence.

[cscs-alps]: https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/skills/cscs-alps/SKILL.md#L10 "accessed 2026-12-28"
[cscs-probes]: https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/skills/cscs-cluster-probes/SKILL.md "accessed 2026-12-28"
[cscs-probe-sh]: https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/probes/probe.sh "accessed 2026-12-28"
[cscs-probe-readme]: https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/probes/README.md#L7 "accessed 2026-12-28"
[cscs-repo]: https://github.com/eth-cscs/cscs-docs/tree/0dd398218622a17d00a1ca9eda33501be13b4b8f/skills "accessed 2026-12-28"
[cscs-agents]: https://docs.cscs.ch/agents/ "accessed 2026-12-28"
[cscs-publish]: https://github.com/eth-cscs/cscs-docs/blob/0dd398218622a17d00a1ca9eda33501be13b4b8f/docs/contributing/skills.md "accessed 2026-12-28"
[cscs-old]: https://github.com/eth-cscs/agent-skills/tree/ad0f320c26451a65b07af9b4ae83c09253580c40 "accessed 2026-12-28"
[as-best]: https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/skill-creation/best-practices.mdx#L76 "accessed 2026-12-28"
[as-spec]: https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx#L216-L224 "accessed 2026-12-28"
[as-eval]: https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/skill-creation/evaluating-skills.mdx#L17 "accessed 2026-12-28"
[ucd-nondisc]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/BENCHMARKS.md#L20 "accessed 2026-12-28"
[ucd-oneof]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/BENCHMARKS.md#L39 "accessed 2026-12-28"
[ucd-leak]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/BENCHMARKS.md#L25 "accessed 2026-12-28"
[ucd-testonly]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/BENCHMARKS.md#L78 "accessed 2026-12-28"
[ucd-repo-bench]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/BENCHMARKS.md "accessed 2026-12-28"
[ucd-ctx]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/ucd-hpc/scripts/cluster-context.sh "accessed 2026-12-28"
[ucd-wait]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/ucd-hpc/references/slurm.md#L113 "accessed 2026-12-28"
[ucd-repo]: https://github.com/ucdavis/ucdhpc-cluster-skill/tree/44cebec8823c5872d0516c1651ee7b157eb1e223/ucd-hpc "accessed 2026-12-28"
[ucd-readme]: https://github.com/ucdavis/ucdhpc-cluster-skill/blob/44cebec8823c5872d0516c1651ee7b157eb1e223/README.md#L19 "accessed 2026-12-28"
[isa-slurm]: https://github.com/isambard-sc/skills.isambard.ac.uk/blob/05ddc24fb3d382413945b5349d2134e496c9b91c/site/plugins/isambard/skills/slurm/SKILL.md "accessed 2026-12-28"
[isa-table]: https://github.com/isambard-sc/skills.isambard.ac.uk/blob/05ddc24fb3d382413945b5349d2134e496c9b91c/site/plugins/isambard/skills/slurm/SKILL.md#L77 "accessed 2026-12-28"
[isa-onefact]: https://github.com/isambard-sc/skills.isambard.ac.uk/blob/05ddc24fb3d382413945b5349d2134e496c9b91c/.github/agents/skills-agent.md#L78 "accessed 2026-12-28"
[isa-evals]: https://github.com/isambard-sc/skills.isambard.ac.uk/blob/05ddc24fb3d382413945b5349d2134e496c9b91c/site/plugins/isambard/skills/slurm/evals/evals.json#L5 "accessed 2026-12-28"
[isa-repo]: https://github.com/isambard-sc/skills.isambard.ac.uk/tree/05ddc24fb3d382413945b5349d2134e496c9b91c "accessed 2026-12-28"
[isa-noexec]: https://github.com/isambard-sc/skills.isambard.ac.uk/blob/05ddc24fb3d382413945b5349d2134e496c9b91c/site/plugins/isambard/skills/brics-hpc-ai-code/SKILL.md#L58 "accessed 2026-12-28"
[isa-agents]: https://github.com/isambard-sc/skills.isambard.ac.uk/blob/05ddc24fb3d382413945b5349d2134e496c9b91c/AGENTS.md#L58 "accessed 2026-12-28"
[cir-slurm]: https://github.com/EPCCed/skills.cirrus.ac.uk/blob/2e2c912701c042fb02ebae7b30befa12949e1a5e/site/plugins/cirrus/skills/slurm/SKILL.md "accessed 2026-12-28"
[cir-24h]: https://github.com/EPCCed/skills.cirrus.ac.uk/blob/2e2c912701c042fb02ebae7b30befa12949e1a5e/site/plugins/cirrus/skills/slurm/SKILL.md#L53 "accessed 2026-12-28"
[cir-2d]: https://github.com/EPCCed/skills.cirrus.ac.uk/blob/2e2c912701c042fb02ebae7b30befa12949e1a5e/site/plugins/cirrus/skills/general/SKILL.md#L88 "accessed 2026-12-28"
[cir-docs]: https://docs.cirrus.ac.uk/user-guide/batch/ "accessed 2026-12-28"
[cir-repo]: https://github.com/EPCCed/skills.cirrus.ac.uk/tree/2e2c912701c042fb02ebae7b30befa12949e1a5e "accessed 2026-12-28"
[wcss-discover]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/scripts/discover.sh "accessed 2026-12-28"
[wcss-mon]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/references/monitoring-and-triage.md#L117 "accessed 2026-12-28"
[wcss-acct]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/SKILL.md#L45 "accessed 2026-12-28"
[wcss-route]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/SKILL.md#L54 "accessed 2026-12-28"
[wcss-evals]: https://github.com/dawidlinek/slurm-wcss-skill/tree/eea9919e4f4ee9206722652a35b48c98a7c44d88/evals "accessed 2026-12-28"
[wcss-evalrule]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/evals/README.md#L81 "accessed 2026-12-28"
[wcss-results]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/README.md#L85 "accessed 2026-12-28"
[wcss-repo]: https://github.com/dawidlinek/slurm-wcss-skill/tree/eea9919e4f4ee9206722652a35b48c98a7c44d88 "accessed 2026-12-28"
[wcss-preflight]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/scripts/preflight.sh "accessed 2026-12-28"
[wcss-verify]: https://github.com/dawidlinek/slurm-wcss-skill/blob/eea9919e4f4ee9206722652a35b48c98a7c44d88/scripts/verify.sh "accessed 2026-12-28"
[sw-facts]: https://github.com/khaihernlow/seawulf-claude-code/blob/8c92a3d7a1bbab2282dd2c26b9113bb4cddf68bf/skills/using-seawulf/scripts/cluster-facts.sh "accessed 2026-12-28"
[sw-rules]: https://github.com/khaihernlow/seawulf-claude-code/blob/8c92a3d7a1bbab2282dd2c26b9113bb4cddf68bf/skills/using-seawulf/SKILL.md#L34-L35 "accessed 2026-12-28"
[sw-repo]: https://github.com/khaihernlow/seawulf-claude-code/tree/8c92a3d7a1bbab2282dd2c26b9113bb4cddf68bf/evals "accessed 2026-12-28"
[alcf-qstat]: https://github.com/argonne-lcf/alcf-agent-skillset/blob/f1e41e3fe6f7d057b8ed587b7ede3d72a0aa073d/jobs/qstat.md#L20 "accessed 2026-12-28"
[alcf-qsub]: https://github.com/argonne-lcf/alcf-agent-skillset/blob/f1e41e3fe6f7d057b8ed587b7ede3d72a0aa073d/jobs/qsub.md#L43 "accessed 2026-12-28"
[alcf-etq]: https://github.com/argonne-lcf/alcf-agent-skillset/blob/f1e41e3fe6f7d057b8ed587b7ede3d72a0aa073d/agents/etiquette.md#L44 "accessed 2026-12-28"
[alcf-repo]: https://github.com/argonne-lcf/alcf-agent-skillset/tree/f1e41e3fe6f7d057b8ed587b7ede3d72a0aa073d "accessed 2026-12-28"
[alcf-index]: https://github.com/argonne-lcf/alcf-agent-skillset/blob/f1e41e3fe6f7d057b8ed587b7ede3d72a0aa073d/INDEX.md "accessed 2026-12-28"
[drac-slurm]: https://github.com/ualberta-rcg/drac-agent-skills/blob/c96e5b385220ce5f0ff3c0acb74b75d7e5fe8c68/skills/alliance-slurm/SKILL.md#L43 "accessed 2026-12-28"
[drac-policy]: https://github.com/ualberta-rcg/drac-agent-skills/blob/c96e5b385220ce5f0ff3c0acb74b75d7e5fe8c68/etc/claude-code/CLAUDE.md#L14-L25 "accessed 2026-12-28"
[drac-settings]: https://github.com/ualberta-rcg/drac-agent-skills/blob/c96e5b385220ce5f0ff3c0acb74b75d7e5fe8c68/etc/claude-code/managed-settings.json#L14 "accessed 2026-12-28"
[drac-repo]: https://github.com/ualberta-rcg/drac-agent-skills/tree/c96e5b385220ce5f0ff3c0acb74b75d7e5fe8c68 "accessed 2026-12-28"
[nv-ships]: https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/tao-run-on-slurm/SKILL.md#L35 "accessed 2026-12-28"
[nv-ambig]: https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/tao-run-on-slurm/SKILL.md#L386 "accessed 2026-12-28"
[nv-bench]: https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/tao-run-on-slurm/BENCHMARK.md "accessed 2026-12-28"
[nv-evals]: https://github.com/NVIDIA/skills/blob/6082b69f5fc93f713e7a5a59f6a54708e34bb82d/skills/tao-run-on-slurm/evals/evals.json "accessed 2026-12-28"
[nv-repo]: https://github.com/NVIDIA/skills/tree/6082b69f5fc93f713e7a5a59f6a54708e34bb82d "accessed 2026-12-28"
[lbl-live]: https://github.com/lbnl-science-it/scienceit-docs/blob/538e850dbe6c110b58f9f5133d23e7da6af080e8/skills/lawrencium-hpc/SKILL.md#L105 "accessed 2026-12-28"
[lbl-agents]: https://github.com/lbnl-science-it/scienceit-docs/blob/538e850dbe6c110b58f9f5133d23e7da6af080e8/docs/hpc/ai-tools/ai-agents.md#L40 "accessed 2026-12-28"
[lbl-repo]: https://github.com/lbnl-science-it/scienceit-docs/tree/538e850dbe6c110b58f9f5133d23e7da6af080e8/skills "accessed 2026-12-28"
[rp-help]: https://github.com/runpod/runpod-plugins-official/blob/0758cda39a2e5e9bdb5a6fe438433bcfc8c15e37/plugins/runpod/skills/runpodctl/SKILL.md#L50 "accessed 2026-12-28"
[rp-wait]: https://github.com/runpod/runpod-plugins-official/blob/0758cda39a2e5e9bdb5a6fe438433bcfc8c15e37/plugins/runpod/skills/runpodctl/SKILL.md#L89 "accessed 2026-12-28"
[rp-notrun]: https://github.com/runpod/runpod-plugins-official/blob/0758cda39a2e5e9bdb5a6fe438433bcfc8c15e37/AGENTS.md#L109 "accessed 2026-12-28"
[rp-repo]: https://github.com/runpod/runpod-plugins-official/tree/0758cda39a2e5e9bdb5a6fe438433bcfc8c15e37/plugins/runpod/skills "accessed 2026-12-28"
[gcloud]: https://github.com/google/skills/blob/d2539b36e10eaa0bdf82cd317e7c2474e36b86a1/skills/cloud/gcloud/SKILL.md#L23 "accessed 2026-12-28"
[pur-gen]: https://github.com/PurdueRCAC/RCAC-Docs/blob/8696dbad402cd95302551b6548be550d492819f6/docs/snippets/agentic-ai/GENERATED.md#L27 "accessed 2026-12-28"
[pur-agents]: https://github.com/PurdueRCAC/RCAC-Docs/blob/8696dbad402cd95302551b6548be550d492819f6/docs/snippets/agentic-ai/gilbreth/agents.d/AGENTS.md#L196 "accessed 2026-12-28"
[pur-ground]: https://github.com/PurdueRCAC/RCAC-Docs/blob/8696dbad402cd95302551b6548be550d492819f6/docs/snippets/agentic-ai/gilbreth/agents.d/AGENTS.md#L35 "accessed 2026-12-28"
[pur-repo]: https://github.com/PurdueRCAC/RCAC-Docs/tree/8696dbad402cd95302551b6548be550d492819f6/docs/snippets/agentic-ai "accessed 2026-12-28"
[clip-next]: https://github.com/CLIP-HPC/skills/blob/1a51b50cca8acd484df268354f106d46a7e8db8f/plugins/cbe/skills/cbe-next/SKILL.md#L36 "accessed 2026-12-28"
[clip-agents]: https://github.com/CLIP-HPC/skills/blob/1a51b50cca8acd484df268354f106d46a7e8db8f/AGENTS.md#L43 "accessed 2026-12-28"
[clip-queue]: https://github.com/CLIP-HPC/skills/blob/1a51b50cca8acd484df268354f106d46a7e8db8f/plugins/cbe/skills/cbe-queue/SKILL.md#L19 "accessed 2026-12-28"
[clip-repo]: https://github.com/CLIP-HPC/skills/tree/1a51b50cca8acd484df268354f106d46a7e8db8f "accessed 2026-12-28"
[nscc-wait]: https://github.com/LBWSquare666/nscc-agent/blob/498c0153f90d5e08670ecb392ea21928ca0f672f/plugins/nscc-agent/skills/nscc/SKILL.md#L59 "accessed 2026-12-28"
[nscc-fix]: https://github.com/LBWSquare666/nscc-agent/blob/498c0153f90d5e08670ecb392ea21928ca0f672f/plugins/nscc-agent/skills/nscc/SKILL.md#L63 "accessed 2026-12-28"
[nscc-loop]: https://github.com/LBWSquare666/nscc-agent/blob/498c0153f90d5e08670ecb392ea21928ca0f672f/plugins/nscc-agent/skills/nscc/SKILL.md#L55 "accessed 2026-12-28"
[nscc-sh]: https://github.com/LBWSquare666/nscc-agent/blob/498c0153f90d5e08670ecb392ea21928ca0f672f/plugins/nscc-agent/skills/nscc/scripts/nscc.sh#L138 "accessed 2026-12-28"
[nscc-repo]: https://github.com/LBWSquare666/nscc-agent/tree/498c0153f90d5e08670ecb392ea21928ca0f672f "accessed 2026-12-28"
[sky-poll]: https://github.com/skypilot-org/skypilot/blob/e1b6b5891ac9eb6e22bd888bf41b137aab341b95/agent/skills/skypilot/SKILL.md#L443 "accessed 2026-12-28"
[sky-info]: https://github.com/skypilot-org/skypilot/blob/e1b6b5891ac9eb6e22bd888bf41b137aab341b95/agent/skills/skypilot/SKILL.md#L53 "accessed 2026-12-28"
[sky-evals]: https://github.com/skypilot-org/skypilot/blob/e1b6b5891ac9eb6e22bd888bf41b137aab341b95/agent/skills/skypilot/evals/evals.json#L9 "accessed 2026-12-28"
[sky-repo]: https://github.com/skypilot-org/skypilot/tree/e1b6b5891ac9eb6e22bd888bf41b137aab341b95/agent "accessed 2026-12-28"
[sky-gen]: https://github.com/skypilot-org/skypilot/blob/e1b6b5891ac9eb6e22bd888bf41b137aab341b95/agent/scripts/generate_references.py "accessed 2026-12-28"
[hx-who]: https://github.com/research-tooling/hpc-experiments/blob/8437e4e27e1d3374c153d127a55281aff1768512/README.md#L41 "accessed 2026-12-28"
[hx-slurm]: https://github.com/research-tooling/hpc-experiments/blob/8437e4e27e1d3374c153d127a55281aff1768512/skills/slurm-experiments/SKILL.md#L38-L45 "accessed 2026-12-28"
[naiv]: https://github.com/NAIVlab/run-skills/blob/3eba8633ec775779626ece2bde3828fe26d9456d/skills/remote-run/SKILL.md#L31-L32 "accessed 2026-12-28"
[k8s-tiers]: https://github.com/k8s-servant/k8s-skills/blob/72a97e4a64d6b461df33dac87110a7fef6e6a641/README.md#L78 "accessed 2026-12-28"
[k8s-repo]: https://github.com/k8s-servant/k8s-skills/tree/72a97e4a64d6b461df33dac87110a7fef6e6a641 "accessed 2026-12-28"
[k8s-oom]: https://github.com/k8s-servant/k8s-skills/blob/72a97e4a64d6b461df33dac87110a7fef6e6a641/tests/k8s-workload-troubleshooting/oom-killed/expected.md "accessed 2026-12-28"
[plg]: https://github.com/ofurman/plgrid-skill/blob/7f7fdf1657f1e45ede4ff805fb159d8e44c25858/plgrid-run/SKILL.md "accessed 2026-12-28"
[sp-prohibit]: https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/skills/writing-skills/SKILL.md#L259 "accessed 2026-12-28"
[sp-evals]: https://github.com/prime-radiant-inc/superpowers-evals/tree/f993ea5561f801ba05c7382f56eed2c29d9732c4 "accessed 2026-12-28"
[sp-agents]: https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/AGENTS.md#L99-L110 "accessed 2026-12-28"
[sp-size]: https://github.com/obra/superpowers/blob/522986dabe61efd8bee711a6ffe30df679cf6195/tests/skill-size/test-skill-size.sh#L16 "accessed 2026-12-28"
[sp-repo]: https://github.com/obra/superpowers/tree/522986dabe61efd8bee711a6ffe30df679cf6195 "accessed 2026-12-28"
[oa-repo]: https://github.com/openai/skills/tree/49f948faa9258a0c61caceaf225e179651397431/skills/.curated "accessed 2026-12-28"
[addy]: https://github.com/addyosmani/agent-skills/tree/702dac3bb2282d8c88c003acb15070e21331cd08/evals "accessed 2026-12-28"
[gt-repo]: https://github.com/HCAI-Lab-GT/gt-hive/tree/b0f01df51eca2ef9b8b5393c94d1de01b23bfdc6/evals/triggers "accessed 2026-12-28"
[az-repo]: https://github.com/microsoft/azure-skills/blob/0d4ddd407ee765b60b432b58b725ee0a7094e19e/README.md#L393 "accessed 2026-12-28"
[hc-agents]: https://github.com/hashicorp/agent-skills/blob/5e30fa5c867ba6777c37e4206babfd08049c396f/AGENTS.md#L45 "accessed 2026-12-28"
[aws-readme]: https://github.com/aws/agent-toolkit-for-aws/blob/554ab0a7d67c5f12181c09873c1cf19afa3b270a/README.md#L234 "accessed 2026-12-28"
[sc-145]: https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/SKILL.md#L145 "accessed 2026-12-28"
[sc-pack]: https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/scripts/package_skill.py#L24 "accessed 2026-12-28"
[an-repo]: https://github.com/anthropics/skills/tree/719bc4d770751e89b8937629f83a2f87bcdef070 "accessed 2026-12-28"
[cc-evals]: https://code.claude.com/docs/en/plugin-evals "accessed 2026-12-28"
[nersc-repo]: https://github.com/NERSC/coding-agents/tree/b1ee22b3b3f64193c6b6b34f211789fdafe93591 "accessed 2026-12-28"
[nersc-md]: https://github.com/NERSC/coding-agents/blob/b1ee22b3b3f64193c6b6b34f211789fdafe93591/claude/.claude/CLAUDE.md#L8 "accessed 2026-12-28"
[nersc-readme]: https://github.com/NERSC/coding-agents/blob/b1ee22b3b3f64193c6b6b34f211789fdafe93591/README.md "accessed 2026-12-28"
[rk-repo]: https://github.com/RIKEN-RCCS/HPC-Agentic-SDK/tree/0122dacca91a7de159e3877872646be1468cb9ec "accessed 2026-12-28"
[rk-submit]: https://github.com/RIKEN-RCCS/HPC-Agentic-SDK/blob/0122dacca91a7de159e3877872646be1468cb9ec/rookery/plugins/hpc-hokusai/skills/hokusai-submitting-jobs/SKILL.md#L92 "accessed 2026-12-28"
[olcf]: https://github.com/olcf/foundational_hpc_skills/tree/9fd51144377e0ce7cd11b07d8140506273f672ef "accessed 2026-12-28"
[clemson]: https://docs.rcd.clemson.edu/software/applications/ai_code_assistants/agent_skills_palmetto/ "accessed 2026-12-28"
