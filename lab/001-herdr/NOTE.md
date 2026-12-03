# herdr

Status: read, not yet run. CI result is added by the `try` workflow.

## What it is
herdr keeps terminal sessions running in a background server, so work survives a closed client or a dropped SSH connection. It is for developers who run several coding agents, such as Claude Code or Codex, in terminal panes and need to see which are working, blocked, or idle.

## How it orchestrates
- Units of work: panes, grouped into tabs and workspaces. A pane holds a shell or a recognized coding agent, which can have a unique name.
- Next step: decided by the caller, a person or another agent, through the CLI. herdr reports each agent's state but does not plan tasks.
- State: terminals and layout live in the background server. Layout is restored after a restart; running processes are not.
- Tools: agents call the `herdr` CLI or its socket API to split panes, start agents, send prompts, read output, and wait for state changes.
- Human step-in: the user attaches to the TUI and sees every pane. Blocked dialogs go back to the user.

## Minimal example
```bash
# inside a herdr-managed pane (HERDR_ENV=1)
herdr pane split --current --direction right --cwd "$PWD" --no-focus
# read the new pane ID from .result.pane.pane_id, then:
herdr agent start reviewer --kind codex --pane <returned-pane-id>
herdr agent prompt reviewer "Review the current diff and report only actionable findings." --wait --timeout 120000
herdr agent read reviewer --source recent-unwrapped --lines 120
```
Source: `skills/herdr/SKILL.md`

## Setup
Install, as the README documents it:
```bash
curl -fsSL https://herdr.dev/install.sh | sh
```
Then run `herdr`. The README also lists Homebrew and mise. No herdr account or API key appears in the files read. Which agent kinds need their own account or key is not verified.

## Fits / does not fit
- Fits: running several coding agents side by side and seeing which is blocked.
- Fits: long terminal work that must survive a closed SSH session.
- Does not fit: teams that want herdr to plan or route tasks.
- Does not fit: restoring running agent processes after a machine restart.

Verdict: herdr is a terminal runtime, not an agent framework; it keeps agent panes alive and shows which are working, blocked, or idle.
