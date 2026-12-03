# anomalyco/opencode

Status: read, not yet run. CI result is added by the `try` workflow.

## What it is
OpenCode is an open source AI coding agent that runs in the terminal, with a desktop app and a web app in the same repository. It is for developers who want an agent to read, edit and run commands in their own project.

## How it orchestrates
- Units of work: two primary agents, `build` (full access) and `plan` (read-only), switched with the Tab key. A `general` subagent handles complex searches and multistep tasks (README.md).
- Delegation: the `subagent` tool starts a child session and returns a sessionID at once. The parent is notified when the child goes idle (packages/core/src/tool/plugin/subagent.ts).
- Next step: the model picks each tool call inside a session. The repo does not show a separate workflow engine (not verified in full).
- State: sessions are kept in a SQLite file, `opencode.db` by default, in the data directory (packages/cli/src/database-path.ts).
- Human control: the `plan` agent asks before running bash commands, and subagent runs go through a permission check (README.md, subagent.ts).

## Minimal example
```json
{
  "agent": "general",
  "description": "Find config loading",
  "prompt": "Find where the config file is loaded. List the functions involved. Do not edit files."
}
```

Source: packages/core/src/tool/plugin/subagent.ts (tool input schema, not a docs example)

## Setup
```bash
npm i -g @opencode/cli@latest
opencode
```

The README also lists brew, mise, pacman and nix. Not verified: whether a model API key or account is needed on first run, since the README does not say.

## Fits / does not fit
Fits:
- Hands-on coding in a local repository, with a read-only `plan` agent for unfamiliar code.
- Handing a search or a multistep task to a child session.

Does not fit:
- Unattended runs that should never stop for approval, since permission checks are part of the design.
- Non-coding agent workflows across many services (not verified; the repo is a coding tool).

Verdict: OpenCode is a terminal coding agent with a built-in subagent tool, suited to hands-on code work rather than a general agent workflow platform.
