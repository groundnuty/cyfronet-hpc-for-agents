# Setting it up

For the person who owns the PLGrid account. The agent reads the skill, not this
page.

## 1. Check that you can log in without a prompt

You need a PLGrid account, an active grant, and access to the cluster turned on in
the [PLGrid Portal](https://portal.plgrid.pl). The agent uses your SSH aliases, so
put them in `~/.ssh/config`:

```
Host athena ares helios
    HostName %h.cyfronet.pl
    User <your PLGrid login>
    IdentityFile ~/.ssh/<your key>
    ServerAliveInterval 60
```

`ssh ares true` must return without asking anything.

## 2. Install the skill

```bash
npx skills add groundnuty/cyfronet-hpc-for-agents -g -a claude-code -a codex -a opencode -a antigravity
```

Leave out the tools you do not use. This puts one copy into `~/.agents/skills`, which Codex and
OpenCode read, and links it for the others. Without Node.js:

```bash
git clone https://github.com/groundnuty/cyfronet-hpc-for-agents.git
mkdir -p ~/.agents/skills ~/.claude/skills
cp -r cyfronet-hpc-for-agents/skills/run-jobs-on-cyfronet-hpc ~/.agents/skills/
ln -s ~/.agents/skills/run-jobs-on-cyfronet-hpc ~/.claude/skills/run-jobs-on-cyfronet-hpc
```

## 3. Add a reminder

Agents often do not notice that a skill applies, especially smaller models, and
long sessions forget it. One line in the instructions that your tool always loads
helps:

> For any work on the Cyfronet clusters Athena, Ares or Helios, load the skill
> `run-jobs-on-cyfronet-hpc` first, and again after the conversation was
> shortened or when a job has finished.

| Tool | File |
|---|---|
| Claude Code | `~/.claude/CLAUDE.md` |
| Codex | `~/.codex/AGENTS.md` |
| OpenCode | `~/.config/opencode/AGENTS.md` |
| Antigravity | `~/.gemini/AGENTS.md` |

## 4. Decide what the agent may do over SSH

The skill tells the agent to run its own jobs without asking. Your tool decides
whether it can.

| Tool | Without changes | To let it work alone |
|---|---|---|
| Claude Code | Follows your permission mode. With the sandbox on, `ssh` fails | `sandbox.excludedCommands: ["ssh *", "scp *"]`, and allow rules for `ssh ares *` and so on |
| Codex | Sandboxed, asks for each `ssh` | In its rules file: `prefix_rule(pattern=["ssh","ares"], decision="allow")` |
| OpenCode | Runs every command, no sandbox | Nothing. For more control add `ask` rules |
| Antigravity | Sandboxed, asks | Allow `command(ssh ares)` |

Taken from the tools' documentation in December 2026; only OpenCode was tried.

**Think before you allow it.** A rule for `ssh ares` permits every command there,
under your login, including deleting your files. The skill tells the agent to keep
to its own jobs and folders, but that is advice and no lock. If you prefer to
approve each job, do not add the rule, so that every `ssh` asks. A rule that looks for
`sbatch` or `scancel` misses a script that calls them.

## 5. Keep it current

`npx skills update -g`, or pull the repository and copy the folder again. The agent copies the scripts to the
clusters by itself.
