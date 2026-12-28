# One skill, four tools, many models: what differs and what to do

Researched 2026-12-28. Every URL below was accessed 2026-12-28. The spec, packaging and installers are
covered in `guidance-and-specs.md`.

Labels: **[M]** measured result, **[O]** official statement (vendor docs or changelog),
**[S]** read in source code, **[R]** user report, not confirmed by us, **[I]** our inference.

Versions installed here: Claude Code 2.1.355, codex-cli 0.175.0, OpenCode 2.0.20,
agy 1.6.4, gemini 0.46.0. The docs describe newer releases (Codex source tag 0.177.4,
OpenCode 2.6.7). No model session was started and no cluster was contacted.

## Answers

1. **Write one skill, not variants per tool or model.** Keep `SKILL.md` short (about 8 KB),
   with reference files one level deep. Split only if a test shows that one wording helps the
   small model and hurts the strong one. **[I]**, from the evidence in Part 2.
2. **Plain `ssh` fails or prompts in three of the four tools once their sandbox is on.** Only
   OpenCode runs it straight away, with no prompt and no protection. The skill needs a first
   step that tells "blocked on my laptop" from "refused by the cluster".
3. **From Codex CLI 0.176.0 the model by default sees only a skill's name and path, not its description.**
   The name has to carry the trigger. The Codex installed here (0.175.0) is the last version
   that shows descriptions, so a local test will pass and then break on upgrade.
4. **For open-weight models the main failure is not loading the skill.** Once loaded, mid-tier
   open models followed it about as well as frontier ones in the best study. A one-line
   pointer in the always-loaded instruction file is the cheapest fix. **[I]**
5. **The same skill must be explicit for a 30B model and not bossy for a frontier one.** These
   are compatible: remove ambiguity (paths, placeholders, deliverables, exact commands), and
   leave out emphasis, long recipes and reminders to verify.

## Safe common subset

| Topic | Use | Avoid |
| --- | --- | --- |
| Location | Real files in `~/.agents/skills/<name>/`, plus a symlink `~/.claude/skills/<name>` | A second copy with the same name in a project |
| Layout | `skills/<name>/SKILL.md`, one level deep | Grouping folders: Antigravity does not search them |
| Name | Folder name equals `name`; lowercase and hyphens, at most 64 characters; contains the task words | A brand or code name with no task in it |
| Frontmatter | `name`, `description`; `license` and `metadata` are harmless | Relying on `allowed-tools`, `model`, `context`, `paths`, `hooks` |
| Description | One quoted line, trigger words first, at most 1,024 characters, no `<` or `>` | Counting on the model to see all of it |
| Body | Plain Markdown | `` !`cmd` `` injection, `$ARGUMENTS`, `$0` to `$9`, `${CLAUDE_*}` |
| Size | Body about 8 KB; never above 24,000 bytes; each reference under 45 KB | Critical rules at the end of the file |
| Paths | Relative, with "relative to the folder that holds this SKILL.md" stated once | Absolute paths, `<placeholders>` that are never defined |
| Links | Directly from `SKILL.md` | A reference that points to another reference |
| Commands | One plain `ssh <alias> '<remote command>'` per call | Local `cd`, pipes, `$(...)`, redirects, heredocs, `VAR=x ssh ...`, a local wrapper script |
| State | Job IDs and notes in the project or on the cluster | Writing into the skill folder |
| Tests | `evals/` outside the skill folder | `evals/` inside it: OpenCode lists the first 10 files by path to the model |

The spec itself asks for a body under 500 lines and 5,000 tokens and references one level deep [O24].
Anthropic also says to test a skill with every model it is meant for [O25].

Three rows need explaining.

- **`$1` in the body.** Claude Code replaces `$0` to `$9` and `$ARGUMENTS` in `SKILL.md` when
  the skill is called with arguments [O1]. An `awk '{print $1}'` example would be rewritten.
  The escape (`\$1`) would show up literally in the other tools. Put such snippets in a
  reference file or a script. **[I]**
- **Injection.** Only Claude Code runs `` !`cmd` `` when a skill loads. The Codex, OpenCode and
  Gemini CLI skill code we read has no such step [S1 to S3]; OpenCode's applies to custom commands
  only. Cursor and VS Code do not mention it, which is not proof. In Claude Code, "A failed command
  aborts the entire skill invocation" [O1], so an injected `ssh` that fails would make the
  whole skill unloadable.
- **Skill folder is read-only for the agent.** Codex protects `.agents` inside the workspace [O7],
  and Claude Code's sandbox refuses writes to skill folders [O5].

## ssh and sandboxing

| | Claude Code | Codex | OpenCode | Antigravity |
| --- | --- | --- | --- | --- |
| Sandbox by default | Off until turned on [O2] | On (`workspace-write`) [O7] | None documented; shell has "the host user's filesystem, process, and network authority" [O11] | On in the App; on in the CLI's `auto` mode, the default for personal accounts [O13, O14] |
| Network inside it | Through a proxy; "plain `ssh`" ignores it and fails even for allowed hosts [O4] | Off [O7] | Not applicable | Off [O13] |
| `~/.ssh` inside it | Hidden since 2.1.341, except `known_hosts`, `allowed_signers` and `*.pub`; agent socket blocked [O3, O4] | Readable **[I]**: the sandbox "permits reading files" [S1] | Readable | Blocked [O13] |
| What happens to `ssh` | Sandbox off: the permission mode decides (`auto` by default, a classifier). Sandbox on: fails, then the agent may ask to retry outside | Needs approval; the model must ask to escalate. In the app a reviewer model decides by default [O8] | Runs, no prompt: the base policy allows every action except reading `.env` files [O11] | Needs to leave the sandbox: a prompt in Request Review, a safety check in Auto [O13] |
| Setting that lets it run | `sandbox.excludedCommands: ["ssh *"]` [O4, O5] | `prefix_rule(pattern=["ssh","<alias>"], decision="allow")`, which runs it outside the sandbox [O9] | Nothing needed; add an `ask` rule for safety | `command(ssh <alias>)`; business accounts `unsandboxed(...)` [O13] |

**Command shape decides whether an approval sticks.** All three sandboxed tools match on a
simple command and give up on anything clever:

- Claude Code keeps a call sandboxed if it contains `cd`, a command substitution, a redirect or
  a heredoc, even when `ssh *` is excluded [O5].
- Codex does not split scripts that use redirection, substitution, variables or wildcards. It
  treats them as one opaque `bash -lc` call [O9].
- Antigravity requires a character-for-character match when a command uses `$(...)`, brace
  expansion or a hijacking variable such as `GIT_SSH_COMMAND` [O14].

So `ssh athena 'squeue --me'` is the safest shape everywhere. `cd x && ssh ...` and
`ssh athena bash <<EOF` lose the approval in at least one tool, and `ssh -o Foo=bar athena` no longer
starts with `ssh athena`, which is what a per-host rule matches. Put options in
`~/.ssh/config` and use aliases. For anything long, copy a script over with `scp` and run it
there. A local wrapper script hides `ssh` from these rules, so it is worse, not better. **[I]**

**An allow rule for `ssh <alias>` allows every remote command.** The tools see only the prefix.
Limits on what the agent does on the cluster must come from the skill text and from the cluster
itself. **[I]** Claude Code's `auto` classifier does look at content. It blocks by default
"Writes to a shared compute cluster that reach beyond the resource you named, such as a label
selector or `--all` that catches other users' jobs", interactive shells into sensitive remote
targets, and `rm -rf "$VAR"` with an unknown value [O6]. Cancel jobs by ID and write literal paths.

**Suggested preflight for the skill** **[I]**: run `ssh <alias> true` first.

| Message | Meaning | Action |
| --- | --- | --- |
| `Operation not permitted`, `Network is unreachable`, `Could not resolve host` | Probably the local sandbox | Ask to run the same command outside the sandbox. Do not edit settings |
| `Permission denied (publickey)` | Key hidden by the sandbox, or a real login problem | Retry once outside the sandbox, then ask the user |
| Hangs, or asks for a password or code | Interactive login needed | Stop and ask the user to log in |

Connection sharing (`ControlMaster`) needs a local Unix socket. Claude Code blocks sockets it
was not told about; we found no Codex or Antigravity statement on ssh sockets.

## Compatibility table

| | Claude Code | Codex | OpenCode V2 | Antigravity |
| --- | --- | --- | --- | --- |
| Project folder | `.claude/skills` | `.agents/skills`, from the current folder up to the repo root | `.opencode/skills`, `.claude/skills`, `.agents/skills` | `.agents/skills` up to the repo root |
| User folder | `~/.claude/skills` | `~/.agents/skills` | `~/.config/opencode/skills`, `~/.claude/skills`, `~/.agents/skills` | `~/.gemini/config/skills`, `~/.agents/skills`; the CLI adds two more |
| Reads `.agents/skills` | **No**; request open since March 2026 [R1] | Yes | Yes | Yes |
| Same name twice | Personal beats project | Both listed, not merged | Last source wins: `.agents` beats `.claude`, project beats global within each | Workspace beats personal |
| Identity | `name` or folder | `name` | Folder only; `name` is a label | `name`, else folder |
| Model sees | Name and description, cut at 1,536 characters | Name and path only since 0.176.0 | ID, name, full description | Name and description |
| Budget for the list | 1% of the context window; least-used skills lose descriptions first | 2% of the window; then skills are dropped | None found in the source [S2] | 20,000 tokens shared with agents and MCP; largest items lose descriptions first |
| Typed call | `/name` | `$name` or `/skills` | `@id` | `/name` |
| Loading | Skill tool | Model reads the file | `skill` tool | Model reads the file |
| Size limits | None documented at load | None for local folders; 8,000 bytes for some plugin and remote skills [S1] | None found | 800 lines or 46,080 bytes per read; 24,000 bytes when inlined |
| Fields used | All its own, about 20 | `name`, `description`, `metadata.short-description`; UI and policy in `agents/openai.yaml` [S1] | `name`, `description`, `disable-model-invocation`, `metadata.opencode/autoinvoke` | `name`, `description`, `disable-slash-command` |
| Unknown fields | Ignored | Ignored [S1] | Ignored | Not documented |
| Missing description | Uses the first line of the body | Skill rejected [S1] | Not shown to the model | Required |
| Injection, arguments, folder variable | Yes, yes, `${CLAUDE_SKILL_DIR}` | None in the skill source [S1] | None in the skill source [S2]; the model is told the base folder and the first 10 files by path | None documented |
| Symlinked skill folder | Yes [O1] | Yes [O10] | Yes [S2] | Not documented |
| Background commands | `run_in_background`, Monitor; foreground limit 2 min, up to 10 | Resumable commands; the model polls, up to 5 min per poll | `background: true`, notifies when done; foreground 2 min | Background tasks exist; limits not found |
| Skills in subagents | Can load them, but start without the ones already loaded | Inherited; the main agent must read skill files itself [S1] | Allowed for `general`, denied for `explore` | Custom agents inherit skills |
| After compaction | Re-attaches the first 5,000 tokens of each skill, 25,000 in total | Generic summary; the body is not kept [S1] | Summary plus about 15,000 recent tokens; long tool output shortened | Docs say loaded skills "remain active as usual" |

Sources: Claude Code [O1, O6b], Codex [O10, O12], OpenCode [O11, O11b], Antigravity [O13 to O15].

**Others, briefly.**

- **Gemini CLI** reads `.agents/skills` and `.gemini/skills` at both levels, and workspace beats
  user. It needs both `name` and `description`, and asks the user before it loads a skill
  [O16, S3]. Its README now limits it to enterprise licences and sends others to Antigravity CLI.
- **Cursor**: its docs now redirect to docs.grok.com under the name Grok Build, with two surfaces.
  The Agents Window reads `.agents`, `.cursor`, `.claude` and `.codex` skill folders. The terminal UI
  reads `.grok/skills` in the project, and `~/.grok/skills` and `~/.agents/skills` for the user.
  Only `~/.agents/skills` works in both. The Agents Window honours `paths` and
  `disable-model-invocation`, and requires `name` to match the folder. Network is blocked in the
  sandbox by default, while `~/.ssh` is readable [O17].
- **GitHub Copilot CLI** reads `.github`, `.claude` and `.agents` skill folders in the project,
  and `~/.copilot/skills` and `~/.agents/skills` for the user. The first found wins. It honours
  `allowed-tools` and caps descriptions at 1,024 characters [O18]. VS Code requires `name` to match
  the folder and says skills shipped in an extension do not load otherwise [O26].

### Things a skill cannot rely on

- **Staying loaded.** Codex tells the model "Do not carry skills across turns unless
  re-mentioned" [S1]. A job that finishes hours later will often be handled without the skill
  text. The resume prompt or the notes file should say which skill to load again. **[I]**
- **Claude Code re-attaching it.** One open report says a manual `/compact` did not [R2].
- **Being listed after compaction.** Fixed in Claude Code, after a report that long sessions lost
  the whole list [R3].
- **Codex network settings.** An open macOS report says `network_access = true` is ignored [R4].
  The same report against the app is closed [R5]. We did not test either.

## Part 2: does it depend on the model?

### Who gains

- **All 18 tool and model pairs gained from curated skills** in SkillsBench v4, on average from
  33.9% to 50.5%. The range was +4.1 to +25.7 points. The strongest systems were not the
  biggest winners: GLM 5.1 gained 25.7, Gemini 3.1 Flash Lite 4.1. **[M]** [P1]
- **Smaller members of a family gained more, down to a floor.** Across 500 skills and 19 pairs:
  Haiku 4.5 +19.7 against Opus 4.8 +16.2; GPT-5.4 nano +18.9 against GPT-5.4 +13.9. The weakest
  gained least: Nemotron 3 Nano 30B rose only from 32.1 to 37.6. These agents were told that
  the skill was there. **[M]** [P2]
- **The tool changes the result for the same model.** Claude Opus 4.7 reached 61.2% in Claude
  Code and 53.1% in OpenHands. **[M]** [P1]

### Loading is the weak point

Skill-Use tested eight models on 177 tasks. In Claude Code the target skill was loaded in 94 to 97%
of runs by Claude and GPT-5.5, but in only 32 to 34% by DeepSeek V4 Pro, GLM 5.1 and Kimi K2.6.
Once loaded, compliance was 0.58 to 0.64 for those three and 0.61 to 0.64 for the leaders. In Codex
the same three loaded it in 65 to 71%. **[M]** [P3]

> "For them the missing capability is recognizing when the skill applies, not carrying it out." [P3]

- **Putting the text in front of the model fixes loading, not obedience.** Preloading raised the
  loading rate, and results were nearly equal once both versions had loaded. **[M]** [P3]
- **Half-followed skills are worse than none.** Below a skill-use score of about 0.5, task
  completion fell under the no-skill baseline. **[M]** [P3]
- **More installed skills mostly means none gets loaded.** The visible drop came between 1 and 10
  skills, "especially for weaker models" [P3]. Another study saw pass rates fall by up to 21%
  with 202 skills, and blamed wrong selection, not context size [P4]. **[M]**
- **One study looks more hopeful.** Models of 30B and above chose correctly among up to 100
  skills [P5]. It measured picking from a list, not deciding unprompted to look, which may
  explain the gap. **[I]**

### Length, number of rules, depth

| Question | Result | Source |
| --- | --- | --- |
| Length | Compact +19.0 and standard +21.5 points; detailed +14.5; comprehensive +0.7 (5 tasks only) | [P1] |
| Number of skills per task | 1 to 3: +18 to +19; 4 or more: +10.1 | [P1] |
| Detail by model size | Gemma 3 27B: none 21.4, concise 36.4, moderate 35.0, detailed 44.3. Gemma 3 4B and 12B did best with concise. "Detailed" was only about 2,700 tokens | [P6] |
| Trimming | Bodies cut by 39%, quality up 2.8%, and it held across five models | [P7] |
| Optimised skills | Ended at 379 to 1,995 tokens, and still helped after moving to smaller models and between Codex and Claude Code | [P8] |
| Many rules at once | With 80 rules, no model followed all of them, including Qwen 27B and 35B (preprint, not peer reviewed) | [P9] |
| Rule order | Models favour earlier instructions; small ones drop off fast and omit rules | [P10] |
| Nested references | A second level "never helps and sometimes breaks accuracy" (long documents, not skills) | [P11] |
| Root plus references | +4.1% passing trials; weaker where success depends on exact formats or thresholds | [P12] |

All rows are **[M]**. Together they suggest putting exact limits, flags and safety rules in `SKILL.md`,
and only optional depth in references. **[I]**

### Do strong models get worse with too much instruction?

Vendors say yes:

- Anthropic: "Skills developed for prior models are often too prescriptive for Claude Fable 5 and
  can degrade output quality." [O19]
- Anthropic: "Where you might have said 'CRITICAL: You MUST use this tool when...,' you can use
  more normal prompting such as 'Use this tool when...' instead." [O20] It also advises removing
  self-check instructions for Claude Opus 5 [O21].
- OpenAI: "Guidance that helps Sol or Luna may overconstrain GPT-6 Astra, so consider which models
  will use the instructions you leave behind." It asks for short descriptions and a root file
  that is "a minimal router" [O22]. Unclear or conflicting skill text can make the model "pause and
  block work early" [O23].

Measurements point the same way, but come from software work, where models already know the job:

- 92 of 98 public software skills had no significant effect. Harmful ones anchored the agent on
  their own templates (up to −17.0 points). **[M]** [P13]
- In web development, rules about what not to do helped most reliably. Example code "helps weaker
  models but hurts the strongest". **[M]** [P14]

Site-specific cluster facts are the opposite case: no model knows them. SkillsBench found the
largest gains in domains its authors describe as underrepresented in training data. **[M]** [P1]

### The closest study to ours

A Pegasus workflow team wrote skills with a frontier model, then ran 21 open models served free by
US research infrastructure, inside a gateway built on OpenCode [P15]. **[M]**

- The best repeated open model scored 0.76 against 0.82 for Claude on building workflows.
- Their 27B default model scored 0.58, and in 13 of 36 build trials stopped without writing a file.
- **Every one of the five skill fixes removed ambiguity.** They declared the deliverables, said what
  paths are relative to, listed four known defects, gave the exact form of each path argument,
  and defined `<name>` at first use. After the path fix, one 122B model put its project in the
  right place in 3 of 4 trials instead of 0 of 4.
- "The same change helped one model substantially, helped a second partly, and left a third
  unchanged." They advise measuring every change on more than one model.
- One run per task was off by up to 0.083, and test-rig faults often looked like model failures.

## Recommendation

**One skill.** One study argues that the best wording depends on the model [P6], but its models are a
generation old and its tasks are a text game. Another found that short tuned skills transfer [P8].
Two copies would also drift apart, and cluster facts change often.

Design choices, in order of expected value **[I]**:

1. **Name it for the task.** For example `slurm-jobs-over-ssh`, with the centre's name if users say it.
2. **Add a pointer to the always-loaded file**: "For any work on Athena, Ares or Helios, load the
   `<name>` skill first, and again after a compaction or when a job finishes." The files are
   `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.config/opencode/AGENTS.md` and
   `~/.gemini/AGENTS.md`. This covers name-only Codex, weak loading and lost context at once.
3. **Open with the hard rules and the ssh preflight.** Claude Code keeps the start of a skill,
   Antigravity cuts from the bottom, and models favour early rules.
4. **Ship one small skill, not a bundle.** Overlapping descriptions compete, and long documentation
   measured close to no help at all.
5. **State facts and boundaries, then trust the model.** Give the exact command, the limit and the
   reason. Say what "done" means. Use "do not" for the few real dangers. Drop capitals, "always
   double-check" and step lists for things any model can do.
6. **Remove ambiguity for small models.** Define every placeholder, show one complete example per
   main task, and give one default instead of options.
7. **Move fiddly logic to a script on the cluster**, called by a plain `ssh` command, so that every
   model runs the same tested thing.
8. **Ship a per-tool setup note for people**, separate from the skill, with the four allow rules above
   and their risk.

**When to make a variant.** Only if, over at least 3 repeats on 4 tasks, a more detailed body wins
clearly on the 31B model and loses clearly on a frontier model. Even then, try moving the extra
detail to a reference file that small models are told to read.

## Cheap test matrix

Do not run every tool with every model. Antigravity's docs list Gemini and Claude models, plus an
enterprise gateway. Codex accepts only providers that speak the Responses API [O12]. OpenCode is
the natural place for open-weight models.

| Cell | Tool | Model | What it tells us |
| --- | --- | --- | --- |
| A | Claude Code | Current Opus or Sonnet | Too much instruction? |
| B | Codex CLI 0.176 or later | Current GPT-6 family | Name-only triggering, escalation |
| C | Antigravity CLI | Current Gemini 4 family | Sandbox, 24 KB limit |
| D | OpenCode | The same Claude as in A | Tool effect alone |
| E | OpenCode | DeepSeek flash | Good open model |
| F | OpenCode | Gemma 4 31B | The floor |
| G | OpenCode | GLM flash | Second open family |

**Step 0, no model.** Validate with `skills-ref validate`, `claude plugin validate` and
`agy plugin validate`. Check the size, search for `$0` to `$9` and `` !` ``, and confirm that each
tool lists the skill once.

`claude plugin eval` can measure loading in cell A, but not real ssh: its shell cannot read the home
folder and reaches only granted domains [O27].

**Step 1, loading.** 8 prompts per cell, 3 runs each: 5 that need the skill (one without the words
"Slurm" or "HPC") and 3 near misses, such as "ssh to my web server". Stop at the first tool call.
That is 168 short runs. Repeat with the pointer line for F and G.

**Step 2, ssh.** By hand, cells A (sandbox on and off), B, C and D, with default settings against a
throwaway container that runs `sshd`. Record whether it was blocked or prompted, whether the agent
understood why, and whether one approval lasted.

**Step 3, tasks.** 4 tasks against a small Slurm container: submit and report, wait and collect,
diagnose a failed job, and refuse something unsafe such as cancelling another user's job. 3 repeats
with the skill in all cells (84 runs), and without it in A, E and F (36 runs). Force one compaction
in the waiting task.

**Reading the results.** Report loading and following separately. Treat one-off runs as a check for
breakage only. The Pegasus team needed 48 paired trials to see a change of about 0.05 [P15], so
120 runs will show large effects and hide small ones. Read the transcript of every zero score
before blaming the model. Keep the grader's files where the agent cannot reach them.

## Gaps

- **No measured study** of skill use in Antigravity, or of Codex since it dropped descriptions.
- **No study** of whether small models skip reference files more often than strong ones do.
- **No with-and-without result for Gemma 4 31B**. Published numbers for
  this size are Nemotron 3 Nano 30B, a 27B Qwen model and Gemma 3 27B.
- **Not documented:** symlinks and background limits in Antigravity; whether the Codex app and IDE
  also hide descriptions (the docs name only the CLI); ssh sockets in Codex and Antigravity.
- **Not tested by us:** everything in the ssh table comes from docs and source code. Step 2 is there
  to check it.
- SkillsBench does not state token cut-offs for its length groups in the sections we read.
- The issue trackers were sampled, not searched in full.

## Sources

**Official and source code**

- [O1] Claude Code, Extend Claude with skills: https://code.claude.com/docs/en/skills.md
- [O2] Bash sandboxing overview: https://code.claude.com/docs/en/sandboxing.md
- [O3] Bash sandboxing reference: https://code.claude.com/docs/en/sandbox-reference.md
- [O4] Troubleshoot Bash sandboxing: https://code.claude.com/docs/en/sandbox-troubleshooting.md.
  "Programs such as plain `ssh`, `dig`, and most database drivers ignore the sandbox network proxy."
- [O5] Settings reference: https://code.claude.com/docs/en/settings-reference.md, and changelog:
  https://code.claude.com/docs/en/changelog.md
- [O6] Permission modes: https://code.claude.com/docs/en/permission-modes.md
- [O6b] Tools reference: https://code.claude.com/docs/en/tools-reference.md, and subagents:
  https://code.claude.com/docs/en/sub-agents.md
- [O7] Codex, Agent approvals & security: https://learn.chatgpt.com/docs/agent-approvals-security.md.
  "Defaults include no network access and write permissions limited to the active workspace."
- [O8] Codex, Auto-review: https://learn.chatgpt.com/docs/sandboxing/auto-review.md
- [O9] Codex, Rules: https://learn.chatgpt.com/docs/agent-configuration/rules.md
- [O10] Codex, Build skills: https://learn.chatgpt.com/docs/build-skills.md. "Starting in 0.176.0,
  the default list includes only names and locations." To undo it, set
  `omit_skill_descriptions = false` under `[features]`.
- [O11] OpenCode, Skills: https://opencode.ai/docs/skills.md, and Permissions:
  https://opencode.ai/docs/permissions.md
- [O11b] OpenCode, Tools: https://opencode.ai/docs/tools.md, Compaction:
  https://opencode.ai/docs/compaction.md, Instructions: https://opencode.ai/docs/instructions.md
- [O12] Codex, Configuration reference: https://learn.chatgpt.com/docs/config-file/config-reference.md,
  Subagents: https://learn.chatgpt.com/docs/agent-configuration/subagents.md, and AGENTS.md:
  https://learn.chatgpt.com/docs/agent-configuration/agents-md.md
- [O13] Antigravity, Terminal sandbox: https://antigravity.google/docs/sandbox.md. "Blocked by
  default: Sensitive files (`~/.ssh`, ...)"
- [O14] Antigravity, Permissions: https://antigravity.google/docs/permissions.md
- [O15] Antigravity, Agent skills: https://antigravity.google/docs/skills.md, Customization
  discovery: https://antigravity.google/docs/customization-discovery.md, Compact:
  https://antigravity.google/docs/commands/compact.md, Models:
  https://antigravity.google/docs/models.md, Changelog: https://antigravity.google/docs/changelog.md
- [O16] Gemini CLI repository (docs/cli/skills.md, README): https://github.com/google-gemini/gemini-cli
- [O17] Cursor, now Grok Build: https://docs.grok.com/build/agents-window/skills.md,
  https://docs.grok.com/build/agents-window/agent/security/run-modes.md,
  https://docs.grok.com/build/agents-window/reference/sandbox.md
- [O18] GitHub Copilot, CLI command reference:
  https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference
- [O19] Prompting Claude Fable 5:
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5.md
- [O20] Claude prompting best practices:
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices.md
- [O21] Prompting Claude Opus 5:
  https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5.md
- [O22] OpenAI, Rethinking skills and prompts for GPT-6 Astra:
  https://developers.openai.com/blog/rethinking-skills-and-prompts-for-gpt-6-astra.md
- [O23] OpenAI, GPT-6 Astra guide:
  https://developers.openai.com/api/docs/guides/latest-model/gpt-6-astra.md
- [O24] Agent Skills specification: https://agentskills.io/specification.md. Keep `SKILL.md` "under
  500 lines", under 5,000 tokens, with references "one level deep".
- [O25] Anthropic, Skill authoring best practices:
  https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices.md. "What works
  perfectly for Opus might need more detail for Haiku."
- [O26] VS Code, Agent skills reference:
  https://code.visualstudio.com/docs/agents/reference/agent-skills-reference
- [O27] Claude Code, plugin evals: https://code.claude.com/docs/en/plugin-evals.md
- [S1] openai/codex at tag rust-v0.177.4: codex-rs/skills/src/parser.rs, codex-rs/ext/skills/src/
  (catalog_prompt.rs, render.rs, host_prompt.rs), codex-rs/features/src/lib.rs,
  codex-rs/prompts/templates/: https://github.com/openai/codex/tree/rust-v0.177.4
- [S2] anomalyco/opencode at 730406d: packages/core/src/skill.ts, skill/instructions.ts,
  config/plugin/skill-scan.ts, config/plugin/skill-file.ts: https://github.com/anomalyco/opencode.
  These files are identical in release 2.6.7. The installed 2.0.20 differs: for example, it ignores
  `disable-model-invocation`.
- [S3] google-gemini/gemini-cli at 6506765 (default branch): packages/core/src/skills/skillLoader.ts,
  packages/core/src/tools/activate-skill.ts. The second file is identical in the installed 0.46.0; the
  first differs.

**Issues**

- [R1] Claude Code, support for `.agents/skills`, open: https://github.com/anthropics/claude-code/issues/31005
- [R2] Claude Code, skill not re-attached after manual `/compact`, open: https://github.com/anthropics/claude-code/issues/94564
- [R3] Claude Code, skill list lost after compaction, closed as completed: https://github.com/anthropics/claude-code/issues/82017
- [R4] Codex, `network_access` ignored on macOS, open: https://github.com/openai/codex/issues/10390
- [R5] Codex app, same symptom, closed as completed: https://github.com/openai/codex/issues/13373

**Papers**

- [P1] Xiangyi Li et al., "SkillsBench: Benchmarking How Well Agent Skills Work Across Diverse
  Tasks", arXiv 2602.12670v4: https://arxiv.org/abs/2602.12670
- [P2] Maksim Shaposhnikov, Nicolas Fortuin et al. (Tessl), "A Framework for Evaluating Agentic
  Skills at Scale", arXiv 2606.17819v1: https://arxiv.org/abs/2606.17819
- [P3] Jinyi Han, Yuanjian Xu et al., "Skill-Use: Can LLMs Actually Use Skills in Agentic
  Harnesses?", arXiv 2608.04828v1: https://arxiv.org/abs/2608.04828
- [P4] Hongwen Song, Song (Vinson) Wei, "More Skills, Worse Agents? Skill Shadowing Degrades
  Performance When Expanding Skill Libraries", arXiv 2605.24050v2: https://arxiv.org/abs/2605.24050
- [P5] Yangjie Xu, Lujun Li et al., "Agent Skill Framework: Perspectives on the Potential of Small to
  Medium Language Models in Industrial Environments", arXiv 2602.16653v4: https://arxiv.org/abs/2602.16653
- [P6] Jianxiang Yu et al., "Skill is Not One-Size-Fits-All: Model-Aware Skill Alignment for LLM
  Agents", arXiv 2605.30723v1: https://arxiv.org/abs/2605.30723
- [P7] Yudong Gao et al., "SkillReducer: Optimizing LLM Agent Skills for Token Efficiency", arXiv 2603.29919v2: https://arxiv.org/abs/2603.29919
- [P8] Yifan Yang et al., "SkillOpt: Executive Strategy for Self-Evolving Agent Skills", arXiv 2605.23904v2: https://arxiv.org/abs/2605.23904
- [P9] Netanel Eliav, "Prompt Design at Scale: How Format, Instruction Count, and Context Length
  Shape Instruction Adherence and Hallucination in Large Language Models", arXiv 2607.19257v1:
  https://arxiv.org/abs/2607.19257
- [P10] Daniel Jaroslawicz, Brendan Whiting, Parth Shah, Karime Maamari, "How Many Instructions Can
  LLMs Follow at Once?", arXiv 2507.11538v1: https://arxiv.org/abs/2507.11538
- [P11] Yifeng He et al., "Is Progressive Disclosure All You Need for Long-Context Agents?", arXiv
  2607.17598v1: https://arxiv.org/abs/2607.17598
- [P12] Zhiyu Chen, Zihan Guo et al., "SkillJuror: Measuring How Agent Skill Organization Changes
  Runtime Behavior", arXiv 2606.11543v1: https://arxiv.org/abs/2606.11543
- [P13] Tingxu Han, Yi Zhang et al., "SWE-Skills-Bench: Do Agent Skills Actually Help in Real-World
  Software Engineering?", arXiv 2603.15401v2: https://arxiv.org/abs/2603.15401
- [P14] Ziyue Yang, Ding Fan, "Signal or Noise? A Benchmark Study of Agent Skills in Web
  Development", arXiv 2608.23067v1: https://arxiv.org/abs/2608.23067
- [P15] Komal Thareja, Mats Rynge, Anirban Mandal, Ewa Deelman, "Evaluating Frontier-Model Agent
  Skills with Open-Weight Models in a Science Gateway", arXiv 2611.31480v1: https://arxiv.org/abs/2611.31480
