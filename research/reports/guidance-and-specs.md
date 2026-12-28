# Agent skill structure and evaluations: specs and vendor guidance

State of the sources on 2026-12-28. Every bracketed tag links to a page opened that day; full list at the end. Lines marked **Inference** are mine, not a source's.

## Answers

1. **Spec.** Two required fields (`name`, `description`), four optional. The body has no format rules. Changes in 2026 were clarifications only.
2. **Guidance.** Vendors agree on: short body, only what the agent does not already know, detail in one-level-deep references, freedom matched to fragility. They disagree on description style, on bundling documentation, and on when to write scripts.
3. **One or several.** No source covers one site with several clusters. The closest published pattern is one skill with one reference file per variant.
4. **Packaging.** A plain Git repository with `skills/<name>/SKILL.md` reaches every tool. Plugin manifests are an optional layer on top. The version belongs to the distribution, not to `SKILL.md`.
5. **Evals.** The common convention is `evals/` inside the skill folder. It is not part of the spec, and most installers copy it to users. No source recommends a separate repository.

**Inference, for our design:** one skill with a task-describing name, only the six spec fields, no load-time commands, and `evals/` at the repository root beside `skills/`.

## 1. The spec

| Field | Rule ([spec]) |
| --- | --- |
| `name` | Required. 1-64 characters, lowercase letters, digits, single hyphens, must match the folder name |
| `description` | Required. 1-1024 characters: what it does and when to use it |
| `license`, `metadata` | Optional. `metadata` maps strings to strings |
| `compatibility` | Optional, up to 500 characters: system packages, network access and similar |
| `allowed-tools` | Optional, experimental, space-separated string |

- **Size:** "Keep your main `SKILL.md` under 500 lines", with under 5,000 tokens recommended ([spec]).
- **Folders:** `scripts/`, `references/`, `assets/` are conventions. "A skill directory may contain any files and directories beyond the required `SKILL.md`" ([spec]).
- **2026 changes:** the file's history shows wording fixes only, such as digits in `name` (May), string-valued `metadata` and the open folder structure (August) ([spec-log]). In November the repository gained governance files under an "AAIF Donation" ([repo-log]).

Tools enforce this unevenly:

- **Claude Code** makes every field optional ([cc-skills]).
- **OpenCode** takes the ID from the path: "The file path determines the skill ID" ([opencode]).
- **VS Code** does not load a skill whose name and folder differ ([vscode-ref]).
- **claude.ai uploads** reject any field outside the six ([cc-skills]).

## 2. Vendor guidance

### Where they agree

- **Leave out what the agent knows.** Test each line with "Would the agent get this wrong without this instruction?" ([as-bp]). OpenAI and Anthropic say the same ([codex-creator], [anthropic-bp]).
- **Gotchas matter most.** "The highest-value content in many skills is a list of gotchas", kept in `SKILL.md` because the agent may not recognise when to open a separate file ([as-bp]; also [lessons]).
- **Match freedom to fragility.** Exact commands for fragile steps, goals and reasons elsewhere ([anthropic-bp], [as-bp], [codex-creator], [gemini-bp]).
- **Give a default, not a menu** ([as-bp], [anthropic-bp]).
- **Say when to open each reference**, and keep references one level deep ([spec], [as-bp], [anthropic-bp]).
- **No README, installation guide or changelog in the skill folder** ([codex-creator]).

### Where they differ

| Topic | Position A | Position B |
| --- | --- | --- |
| Description voice | "Always write in third person" ([anthropic-bp]) | "Use this skill when..." rather than "This skill does..." ([as-desc]) |
| Description reach | "Err on the side of being pushy" ([as-desc]) | Avoid "catchalls that attract unrelated requests" ([codex-creator]) |
| Bundled docs | "Include complete API docs" ([anthropic-bp]) | "Avoid copied manuals, exhaustive catalogs, and generic tutorials already available from authoritative sources" ([codex-creator]) |
| Scripts | "Even if Claude could write a script, pre-made scripts offer advantages" ([anthropic-bp]) | "Prefer instructions over scripts unless you need deterministic behavior or external tooling" ([codex]) |
| Size | Under 500 lines ([spec]) | "A large upper bound is not a target" ([codex-creator]) |

### Findings that change the design

**Codex no longer shows descriptions by default.** From 0.176.0 the initial list holds only names and locations. The advice is to "give it a name that describes the task" ([codex]). Version 0.176.1 shipped on 2026-12-11 ([codex-rel]), so older advice that the description does all the triggering no longer holds there.

**Put essentials first.** After compaction Claude Code re-attaches each skill "keeping the first 5,000 tokens of each" ([cc-skills]).

**Stale facts.**
- Anthropic says not to include information that will become outdated ([anthropic-bp]).
- An Intel engineer reported that a wrong number planted in a skill was repeated 94% of the time and flagged in 3% of answers ([issue-640]). This is one self-reported measurement in an issue, not a reviewed study.
- I found no source that states our rule, "name the live command instead of the number". It is an **inference** from the points above.

**Links have a cost.** Anthropic's enterprise checklist rates URLs and network calls in a skill as a "High" concern for reviewers ([anthropic-ent]).

### Commands run at load time

| Tool | Runs commands when a skill loads? |
| --- | --- |
| Claude Code | Yes, with `` !`command` `` ([cc-skills]) |
| OpenCode | Documented for custom commands ([opencode-cmd]), not for skills ([opencode]); the skill loader shows no such step ([opencode-src]) |
| Gemini CLI | `!{...}` in custom commands ([gemini-cmd]); none seen in the skill activation code ([gemini-src]) |
| Codex, Cursor, VS Code | Not mentioned on their skill pages ([codex], [cursor], [vscode-ref]) |

A proposal to add this to the spec has been open since February ([issue-124]). A contributor there asks whether a model would notice that injected output had gone stale.

In Claude Code, "A failed command aborts the entire skill invocation, not just its own placeholder" ([cc-skills]). **Inference:** a cluster that cannot be reached would hide the whole skill. Tell the agent to run the command instead.

## 3. One skill or several

- **One, split by variant.** Anthropic's and OpenAI's skill-creators both use a `cloud-deploy` example: workflow and selection in `SKILL.md`, then `references/aws.md`, `gcp.md`, `azure.md` ([anthropic-creator], [codex-creator]).
- **Split on different work.** "Split workflows when they have different triggers, inputs, or success criteria" ([openai-skills]).
- **Too narrow has a cost.** "Skills scoped too narrowly force multiple skills to load for a single task" ([as-bp]).
- **The opposing view.** Anthropic's enterprise guide says to start with narrow skills and merge when evals show equal performance ([anthropic-ent]).
- **An HPC precedent.** The UK's Cirrus service publishes five skills split by topic (general, Slurm, Python, modules, MPI), for one system ([cirrus]).

**Inference:** clusters at one site share triggers and success criteria, so one skill fits. Add a per-cluster reference only for differences the agent cannot discover live.

## 4. Packaging, versions, portability

**Locations.** Codex, OpenCode, Cursor, Gemini CLI and Copilot read `.agents/skills/` ([codex], [opencode], [cursor], [gemini], [copilot]). Claude Code's page lists `.claude/skills/` but not `.agents/skills/` ([cc-skills]). OpenCode reads both.

**Installers for a plain repository.**
- `npx skills add` supports Claude Code, Codex, OpenCode, Cursor and many others ([npx]).
- `gh skill install` is in public preview, with `@tag` and `--pin` ([copilot-add]).
- Gemini CLI and Codex have their own installers ([gemini], [codex]).

**Plugins.**
- OpenAI prefers plugins for distribution ([codex]).
- Agent Plugins is a new vendor-neutral format with `plugin.json` at the root and `skills/` beside it ([agent-plugins]).
- Its client list includes VS Code, Cursor, Copilot and Codex, but not Claude Code, OpenCode or Gemini CLI ([ap-clients]).
- Claude Code documents its manifest at `.claude-plugin/plugin.json` ([cc-plugins]). OpenAI accepts Claude-compatible manifests ([openai-plugins]).

**Versions.**
- The spec has no version field. `metadata.version` appears only as an example ([spec]), and a request to standardise it is open ([issue-727]).
- A contributor prefers versioning "as part of the distribution mechanism rather than `SKILL.md`" ([issue-46]).
- With an explicit plugin version, Claude Code "users stay on their cached copy until the string changes" ([cc-market]). Without one, updates follow commits ([cc-loading]).

## 5. Evaluations

### What to test

- **Write evals before extensive documentation**, from failures seen without the skill ([anthropic-bp]).
- **Compare with and without the skill**, in fresh sessions ([as-eval], [cc-skills]).
- **Test triggering separately**, including near-miss prompts that should not trigger ([as-desc], [openai-evals]).
- **Start small:** 2-3 cases ([as-eval]), three ([anthropic-bp]), or 10-20 prompts ([openai-evals]).
- **Check actions as well as answers**, for example which commands ran ([openai-evals]).
- **Test every model you will use** ([anthropic-bp]).

### Where they live

| Source | Location |
| --- | --- |
| agentskills.io guide | "inside your skill directory", with results in a sibling workspace ([as-eval]) |
| Anthropic skill-creator | `evals/evals.json` in the skill ([anthropic-creator], [cc-skills]) |
| NVIDIA SkillEvaluator | "`evals/` inside your skill" ([nvidia]) |
| `claude plugin eval` | `evals/` at the **plugin** root, beside `skills/` ([cc-evals]) |
| OpenAI's eval post | `evals/` in the project that contains the skill ([openai-evals]) |

A spec contributor states that `evals/evals.json` "isn't officially a part of the specification", and that there are "many more possible ways to manage skill evals" ([issue-238]). The skill-creator and `claude plugin eval` formats are incompatible ([cc-evals]).

### Do installers copy them?

| Installer | `evals/` inside the skill folder |
| --- | --- |
| Anthropic `package_skill.py` | Left out: `ROOT_EXCLUDE_DIRS = {"evals"}` ([package]) |
| `npx skills` | Copied; excludes only `metadata.json`, `.git` and Python caches ([npx-hash]) |
| `gh skill install` | Copied; lists every file in the skill's tree ([gh-src]) |
| Gemini CLI, Codex installers | Copied; plain recursive copy ([gemini-install], [codex-install]) |
| Claude Code plugin | The whole plugin directory is copied, so root `evals/` goes too ([cc-loading]) |

These rows come from reading source code, not from running the installers.

Copied evals can reach the agent. OpenCode shows it up to ten supporting files, sorted by path ([opencode-src]), so `evals/` would come before `references/` and `scripts/`. Copilot "automatically discovers all of the files in the skill's directory" ([copilot-add]).

**Inference:** root-level `evals/` keeps test prompts and expected answers away from the agent under every plain-skill installer, and matches the default of `claude plugin eval`.

**A limit for HPC.** When `claude plugin eval` grants Bash, "your home directory and Claude Code configuration are unreadable" and network access is limited to granted domains ([cc-evals]). **Inference:** SSH keys would be unavailable, so tests against a real cluster need our own harness, or fake `ssh`/`sbatch` commands.

## Sources

All accessed 2026-12-28.

| Tag | Source |
| --- | --- |
| [spec] | Agent Skills specification |
| [spec-log] | Commit history of the specification file (GitHub API) |
| [repo-log] | Commit history of the spec repository (GitHub API) |
| [as-bp] | agentskills.io, best practices for skill creators |
| [as-desc] | agentskills.io, optimizing descriptions |
| [as-eval] | agentskills.io, evaluating skills |
| [issue-46] | Spec issue 46, versioning (comments read through the API) |
| [issue-124] | Spec issue 124, dynamic context injection |
| [issue-238] | Spec issue 238, where `evals.json` resides |
| [issue-640] | Spec issue 640, placebo baseline and planted values |
| [issue-727] | Spec issue 727, well-known version keys |
| [anthropic-bp] | Anthropic, skill authoring best practices |
| [anthropic-ent] | Anthropic, skills for enterprise |
| [anthropic-creator] | Anthropic skill-creator, `SKILL.md` |
| [package] | Anthropic skill-creator, `package_skill.py` |
| [lessons] | Anthropic, how we use skills (2026-06-03) |
| [cc-skills] | Claude Code, skills |
| [cc-evals] | Claude Code, test plugins with evals |
| [cc-plugins] | Claude Code, plugins overview |
| [cc-loading] | Claude Code, plugin loading reference |
| [cc-market] | Claude Code, host a marketplace |
| [codex] | OpenAI, build skills (ChatGPT and Codex) |
| [codex-creator] | Codex's current skill-creator |
| [codex-install] | Codex skill-installer script |
| [codex-rel] | Codex releases (GitHub API) |
| [openai-skills] | OpenAI, build skills for plugins |
| [openai-plugins] | OpenAI, build plugins |
| [openai-evals] | OpenAI, testing agent skills with evals |
| [opencode] | OpenCode, skills |
| [opencode-cmd] | OpenCode, commands |
| [opencode-src] | OpenCode source, `skill.ts` |
| [cursor] | Cursor, skills (the page calls the product "Grok Build"; updated 2026-11-23) |
| [gemini] | Gemini CLI, skills |
| [gemini-bp] | Gemini CLI, skill best practices |
| [gemini-cmd] | Gemini CLI, custom commands |
| [gemini-src] | Gemini CLI source, `activate-skill.ts` |
| [gemini-install] | Gemini CLI source, `skillUtils.ts` |
| [copilot] | GitHub, about agent skills |
| [copilot-add] | GitHub, adding agent skills for Copilot |
| [gh-src] | GitHub CLI source, skill discovery |
| [vscode-ref] | VS Code, agent skills reference |
| [npx] | `skills` CLI, README |
| [npx-hash] | `skills` CLI source, exclusion list |
| [agent-plugins] | Agent Plugins, home page |
| [ap-clients] | Agent Plugins, compatible clients |
| [nvidia] | NVIDIA SkillEvaluator, eval datasets |
| [cirrus] | Cirrus skills site |

## Gaps

- **Several clusters at one site:** no spec or vendor guidance found.
- **Separate eval repository:** no source recommends or discusses it. I ran one dedicated search.
- **Load-time commands in Codex, Cursor and Copilot:** I found no mention, which does not prove they lack the feature.
- **Installers:** read, not run. A dry run should confirm the copy table before we rely on it.
- **Claude Code and root `plugin.json`:** the evals page accepts one, but I found no statement that Claude Code supports the Agent Plugins format.
- **Conflict inside Anthropic's docs:** the best-practices page says there is no built-in way to run evals, while Claude Code documents `claude plugin eval` (v2.1.269 or later). I treat the Claude Code page as current.
- **openai/skills is deprecated** in its own README. I used the skill-creator in `openai/codex` instead, so older quotes from the deprecated copy may still circulate.

[spec]: https://agentskills.io/specification.md
[spec-log]: https://api.github.com/repos/agentskills/agentskills/commits?path=docs/specification.mdx&per_page=60
[repo-log]: https://api.github.com/repos/agentskills/agentskills/commits?per_page=60
[as-bp]: https://agentskills.io/skill-creation/best-practices.md
[as-desc]: https://agentskills.io/skill-creation/optimizing-descriptions.md
[as-eval]: https://agentskills.io/skill-creation/evaluating-skills.md
[issue-46]: https://api.github.com/repos/agentskills/agentskills/issues/46/comments
[issue-124]: https://api.github.com/repos/agentskills/agentskills/issues/124
[issue-238]: https://api.github.com/repos/agentskills/agentskills/issues/238/comments
[issue-640]: https://api.github.com/repos/agentskills/agentskills/issues/640
[issue-727]: https://api.github.com/repos/agentskills/agentskills/issues/727
[anthropic-bp]: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices.md
[anthropic-ent]: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/enterprise.md
[anthropic-creator]: https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md
[package]: https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/scripts/package_skill.py
[lessons]: https://claude.com/blog/lessons-from-building-claude-code-how-we-use-skills
[cc-skills]: https://code.claude.com/docs/en/skills.md
[cc-evals]: https://code.claude.com/docs/en/plugin-evals.md
[cc-plugins]: https://code.claude.com/docs/en/plugins/overview.md
[cc-loading]: https://code.claude.com/docs/en/plugins/loading.md
[cc-market]: https://code.claude.com/docs/en/plugins/host-marketplace.md
[codex]: https://developers.openai.com/codex/skills.md
[codex-creator]: https://raw.githubusercontent.com/openai/codex/main/codex-rs/skills/src/assets/samples/skill-creator/SKILL.md
[codex-install]: https://raw.githubusercontent.com/openai/codex/main/codex-rs/skills/src/assets/samples/skill-installer/scripts/install-skill-from-github.py
[codex-rel]: https://api.github.com/repos/openai/codex/releases?per_page=100
[openai-skills]: https://developers.openai.com/plugins/build/skills.md
[openai-plugins]: https://developers.openai.com/plugins/build/plugins.md
[openai-evals]: https://developers.openai.com/blog/eval-skills
[opencode]: https://opencode.ai/docs/skills/
[opencode-cmd]: https://opencode.ai/docs/commands/
[opencode-src]: https://raw.githubusercontent.com/anomalyco/opencode/dev/packages/core/src/skill.ts
[cursor]: https://cursor.com/docs/skills
[gemini]: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills.md
[gemini-bp]: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills-best-practices.md
[gemini-cmd]: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/custom-commands.md
[gemini-src]: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/packages/core/src/tools/activate-skill.ts
[gemini-install]: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/packages/cli/src/utils/skillUtils.ts
[copilot]: https://docs.github.com/en/copilot/concepts/agents/about-agent-skills
[copilot-add]: https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/create-skills
[gh-src]: https://raw.githubusercontent.com/cli/cli/trunk/internal/skills/discovery/discovery.go
[vscode-ref]: https://code.visualstudio.com/docs/agents/reference/agent-skills-reference
[npx]: https://raw.githubusercontent.com/vercel-labs/skills/main/README.md
[npx-hash]: https://raw.githubusercontent.com/vercel-labs/skills/main/src/skills/hash.ts
[agent-plugins]: https://agent-plugins.org/
[ap-clients]: https://agent-plugins.org/compatible-clients
[nvidia]: https://docs.nvidia.com/skills/skillevaluator/eval-datasets.md
[cirrus]: https://skills.cirrus.ac.uk/
