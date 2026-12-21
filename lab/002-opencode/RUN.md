# anomalyco/opencode — hands-on

Result: works — opencode-ai 1.19.6 (npm, latest; Bun-built binary), macOS arm64

## Install

```sh
npm install opencode-ai@1.19.6   # postinstall failed (see below), 7.6 s
export XDG_DATA_HOME=./.xdg/data XDG_CONFIG_HOME=./.xdg/config XDG_CACHE_HOME=./.xdg/cache XDG_STATE_HOME=./.xdg/state
npm install opencode-ai@1.19.6   # ok, 3.5 s (warm cache); opencode --version -> 1.19.6
```

The postinstall check runs `opencode --version`, which first creates `~/.local/share/opencode`. That path could not be written here, so the check failed with a misleading "install opencode-darwin-arm64". A local XDG location fixed it. On first use, opencode runs its own `npm install` of the provider SDK.

## Hello run

From the docs: a custom provider in `opencode.json` (`@ai-sdk/openai-compatible`, `baseURL`), then `opencode run "Say hello in five words."`.

1. Hung on the model catalog fetch from models.opencode.ai (blocked here). Fix: `OPENCODE_DISABLE_MODELS_FETCH=1`.
2. Then it looped without end (agent step 14 and counting). opencode always streams, but the local endpoint returns plain JSON, so each reply parsed as empty and the agent called the model again. Fix: `shim/sse_adapter.py`, an environment shim (not glue) that replays the JSON as SSE and logs usage.

Then it worked in 4.2 s with 2 model calls (title generation + answer) and about 13k prompt tokens.

## Shared task

All in `pipeline/opencode.json`:

- **Writer, Checker, Publisher:** subagents (`mode: subagent`), each with a prompt file and a tool allow-list. The writer has no tools; the checker can only read and glob.
- **Orchestration:** a primary agent, `glossary`, calls them through the built-in `task` tool. `permission.task` lets it call only those three. The order and one retry after a rejection are in its prompt.
- **Checker:** the LLM reads `fixtures/existing.md` and answers `APPROVED` or `REJECTED: reason`.
- **Human gate:** the publisher has `edit: {"*": "deny", "*out/*.md": "ask"}`. Headless `opencode run` (also with `--attach`) auto-rejects an `ask`, and with `--auto` approves it. For a real pause, `opencode serve` plus `pipeline/gate.py`: it starts the session over HTTP, polls `GET /permission`, shows the diff and replies `once` (`GATE_AUTO=1`). The session waited until that reply.

`out/roas.md` was produced, by `run.sh ROAS --auto` and by the gated run. In one run the publisher wrapped the page in `---` lines it had been told not to add. Negative test, `CTR`: the checker rejected the draft, the retry went wrong, and nothing was published.

## Numbers

| Measure | Value |
|---|---|
| Install time | 3.5 s (plus the XDG workaround) |
| Pipeline wall time | 42 s (`run --auto`); 40.8 s gated, gate excluded |
| Model calls / tokens | 11 calls, 44,289 in / 4,221 out; gated run 10 calls, 42,468 / 4,196 |
| Glue lines | 3 shell + 40 JSON config + 21 prompt lines; +20 Python for the served gate |
| Resume after kill | yes, manual: killed during the checker, then `opencode run --session <id> "continue"`. The writer was not rerun (33 s, 8 calls) |
| Human gate | built in (`ask` permission); a headless pause needs custom client code |

## What a team should know

1. **Permissions are the best part:** per-agent tools, per-path `ask`/`deny` and which subagents an agent may call are all config, and the gate shows a diff. Sharp edge: path patterns are matched relative to the **git root**, not the run folder. Inside a parent repo, `out/*` never matched, and the write was denied even with `--auto`.
2. **Headless runs cannot wait for a person.** `run` auto-rejects every `ask`. Either approve everything (`--auto`) or use `serve` and `/permission/{id}/reply`, which needs a small client of your own.
3. **Control flow is a prompt.** Order, retry and stop rules depend on the model following them. The CTR retry went wrong, and the publisher changed the text. A plain script is deterministic and a lot cheaper.
4. **Token cost:** about 44k prompt tokens for a 100-word page, because every subagent gets the coding-agent system prompt and tool schemas (not verified how far this can be cut), plus a title-generation call per session.
5. **Sessions persist in SQLite.** A killed run keeps its finished subagent results and continues with `--session`, but nothing resumes on its own.
