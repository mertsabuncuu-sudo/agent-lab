# Yeachan-Heo/oh-my-claudecode — hands-on

Result: partly works — oh-my-claude-sisyphus 5.29.0 (npm, latest), Claude Code 2.1.358 as host, Node 24, macOS arm64. The `omc graph` runtime ran the whole shared task. `omc setup` and the in-session modes (`/autopilot`, `/team`) were not tested.

## Install

```bash
npm i -g oh-my-claude-sisyphus@5.29.0     # 7.4 s, 150 packages
npm i -g @anthropic-ai/claude-code@2.1.358  # 3.3 s, required host
```

Both went into a local prefix with an isolated `HOME`. `omc setup` did not finish: our sandbox forbids writing to `.claude/agents`. That is our limit, not a bug. We used the documented `--plugin-dir` mode instead.

## Hello run

1. **Endpoint.** Claude Code speaks the Anthropic Messages protocol and our endpoint only speaks OpenAI chat completions. Fix: a 45-line local bridge (`pipeline/bridge.mjs`) and `ANTHROPIC_BASE_URL`. A team with an Anthropic key does not need it.
2. **Port clash.** The first attempt hung because another process held our bridge port. Our mistake, not the tool's.
3. **Plugin in Claude Code.** `claude --plugin-dir <package> -p "say hi in three words"` answered, but printed `hooks module did not load: hooks/jev-compaction.mjs`. Impact not verified.
4. **One-agent graph.** `omc graph run g.json` succeeded.

## Shared task

We used `omc graph`, a JSON graph run from the terminal.

| Step | Concept |
|---|---|
| Writer | `agent` node, read-only tools |
| Checker | `command` node running `check.mjs`; prints `ROUTE: pass` or `ROUTE: revise` |
| Retry | `back_edge` to Writer, at most 2 times |
| Human gate | `human-approval` node |
| Publisher | `command` node that copies the draft |

`out/roas.md` was produced. The gate really waited: `run.sh` showed the draft, then approved it with `omc graph approvals decide`. Separately, `denied` ended with exit 1 and no file.

The checker is a trigram comparison, not a model. ROAS passed against the CTR fixture. To force a rejection we added an earlier ROAS page as a fixture. The loop ran and overlap fell (0.67, 0.61, 0.58), but never below our 0.5 limit, so we did not observe a rejected draft that later passed.

## Numbers

| Measure | Value |
|---|---|
| Install time | 7.4 s, plus 3.3 s for Claude Code |
| Pipeline wall time | 13.3 s and 13.3 s (two runs), including about 2 s at the gate |
| Model calls, one run | 6 (44,403 tokens in, 2,124 out); only 2 were our writer |
| Glue lines | 46 (graph 22, checker 12, runner 12), plus the 45-line bridge |
| Resume after kill | yes; `kill -9` in the checker, writer not repeated |
| Human gate | built in |

## What a team should know

- **The graph runtime is the strong part.** Journal, resume, approval and bounded retries come without custom code. Plain scripts need all four written by hand.
- **Resume is not immediate.** After `kill -9`, reruns were refused with exit 19 ("another writer owns this run") for about 20 s, then resumed. The docs give a 30 s lock grace period. A supervisor must retry on exit 19.
- **Agent nodes make hidden calls.** The package resolved Agent SDK 0.1.77 (latest is 0.3.358), which runs its own Claude Code 2.0.77. In a traced one-node run it sent three "Warmup" calls and one git-history call besides ours. That last call sent file names from the enclosing repository to the model. In the pipeline run the four extra calls were about 38,600 of 46,500 tokens.
- **Nodes do not receive earlier output.** An agent sees only its fixed instructions and the goal. Our checker had to read the draft from `journal.jsonl`, and node output is cut at 2,000 characters.
- **An exhausted retry loop looks like a crash.** The third rejection gave exit 70 (`back-edge e3 exceeded its max_traversals of 2`), and `omc graph status` still said `in_progress`. Routing from command output also needs `OMC_GRAPH_OUTPUT_ROUTE=on`; it is off by default.

One batch of three parallel runs stalled for over a minute, and one writer hit its 60 s timeout; the built-in second attempt recovered it. The stall did not return with two parallel runs. Cause not verified.
