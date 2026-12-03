# agent-lab

A lab notebook on AI agent orchestration. One tool a day: read the code, write down how it actually coordinates agents, and try to install it on a clean machine.

I run about ten scheduled marketing pipelines in production (content, reporting, an inbox assistant). This notebook is where I compare the tools that could replace my own glue code, with the same questions asked of each.

## How an entry is made

1. A script takes the next repository from [`queue.json`](queue.json), clones it and prepares a short digest.
2. A small model writes the note from that digest, following [`tasks/daily.md`](tasks/daily.md). It has no shell and never runs the cloned code.
3. The entry's `try.sh` runs in CI on a clean runner with no secrets. The result (exit code, seconds) is committed next to the note.
4. Once a week the notes are compared and one tool gets a hands-on run of the shared task in [`harness/TASK.md`](harness/TASK.md).

Notes say what was read. Numbers in the table come from CI or from the GitHub API, never from the model.

## Entries (2)

| # | Repository | Language | License | Clean install | Verdict |
|---|---|---|---|---|---|
| [002](lab/002-opencode/NOTE.md) | [anomalyco/opencode](https://github.com/anomalyco/opencode) | TypeScript | MIT | installs in 9s | OpenCode is a terminal coding agent with a built-in subagent tool, suited to hands-on code work rather than a general agent workflow platform. |
| [001](lab/001-herdr/NOTE.md) | [herdrdev/herdr](https://github.com/herdrdev/herdr) | Rust | Apache-2.0 | installs in 1s | herdr is a terminal runtime, not an agent framework; it keeps agent panes alive and shows which are working, blocked, or idle. |

## Layout

```
lab/NNN-name/   NOTE.md, try.sh, meta.json, result.json (from CI)
tasks/          the briefs the models work from
harness/        the shared benchmark task and, later, our own harness
weekly/         weekly comparisons
```

MIT licensed. Notes quote small snippets from the repositories they describe; those remain under their own licenses.
