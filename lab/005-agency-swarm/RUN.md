# VRSEN/agency-swarm — hands-on

Result: works — agency-swarm 1.11.0 (pulls openai-agents 0.18.1), Python 3.12.16

## Install

agency-swarm 1.11.0 requires Python >= 3.12. The machine only has 3.10, so I got 3.12 through uv first:

```
python3 -m venv .bootstrap && .bootstrap/bin/pip install --upgrade pip && .bootstrap/bin/pip install uv
UV_PYTHON_INSTALL_DIR=./.uv-python .bootstrap/bin/uv python install 3.12      # 3 s
$(uv python find 3.12) -m venv .venv
UV_CACHE_DIR=./.uv-cache .bootstrap/bin/uv pip install --python .venv/bin/python "agency-swarm==1.11.0"
```

The `uv pip install` took **841 s** for about 250 packages; litellm, fastmcp, fastapi and uvicorn are hard dependencies, not extras. Before that, a plain `pip install agency-swarm==1.11.0` ran for 20 minutes without installing anything and was stopped at my time limit. The cause was not verified. `git clone` failed in the sandbox, so I read the docs and examples from the v1.11.0 release tarball.

## Hello run

I ran the README "Getting Started" example (CEO agent with `@function_tool`, `Agency(ceo, communication_flows=[ceo > dev])`, `await agency.get_response(...)`) as `pipeline/hello.py`, with `OPENAI_BASE_URL`/`OPENAI_API_KEY` set.

- **Break 1:** `AgentsException ... (cause: NotFoundError)`. The underlying Agents SDK calls the Responses API by default, and the local endpoint only serves chat completions. **Fix:** `agents.set_default_openai_api("chat_completions")`.
- **Break 2:** tracing uploads to api.openai.com by default (3 retries, then "giving up"). It was non-fatal but sends data out. **Fix:** `set_tracing_disabled(True)`.

After these two lines, the CEO messaged the Developer, called the tool and answered in 13 s.

## Shared task

`pipeline/glossary.py`:

- **Writer**: entry `Agent`. Its instructions require the format and say to send the draft to Checker, rewrite on REJECT, and reply DONE on OK.
- **Checker**: `Agent` reached through the communication flow `writer > checker` (agency-swarm's built-in `send_message` tool). Its `check_similarity` tool runs difflib against `fixtures/existing.md` and rejects above 0.5. The fixture itself scored 1.00 (REJECT); the ROAS drafts scored 0.03–0.09 (OK).
- **Human gate**: `@function_tool(needs_approval=True)` on `publish`. The Agents SDK stops before the tool runs and returns `result.interruptions`. My `gate()` shows the draft. It calls `input()` with `GATE=interactive` and otherwise auto-approves, then I call `state.approve(item)`.
- **Publisher**: a second entry-point `Agent` owning `publish`, called with `agency.get_response(..., recipient_agent="Publisher")`. `publish` writes the checked draft stored by the tool, not text retyped by the model.

`out/roas.md` was produced: a 42-word definition, a $2,000 → $10,000 example, and three related terms.

## Numbers

| Measure | Value |
|---|---|
| Install time | 841 s (uv), plus a 20 min failed pip attempt |
| Pipeline wall time (gate excluded) | 23.3 s (post-kill rerun with old history: 38.1 s) |
| Model calls / tokens | not counted in code; see endpoint totals |
| Glue lines | 59 non-blank lines (`glossary.py`), including prompts |
| Resume after kill | no: SIGKILL 12 s in, during a check slowed with `SLOW_CHECK=30`. The thread callbacks had saved 2 messages; the restart reloaded them but drafted again from step 1 |
| Human gate | built in (`needs_approval`), but resuming needed about 8 lines of custom code that use the SDK's `Runner` directly |

## What a team should know

1. **Approval on a sub-agent's tool fails silently.** My first version let Writer message Publisher through `send_message`. The approval never surfaced: there were 0 top-level interruptions, Publisher returned an empty reply, and the log said "ToolApprovalItem cannot be converted to an input item". Nothing was published, which is safe, but nobody was asked. The gate only works on a top-level call to the agent that owns the tool.
2. **`Agency` can pause but cannot resume.** `agency.get_response(run_state)` raises `TypeError: 'RunState' object is not iterable`. I resumed with `agents.Runner.run(publisher, state)`, which bypasses the agency's thread persistence. The `ToolApprovalItem` warning also prints on every run.
3. **Persistence is chat history, not checkpoints.** `load/save_threads_callback` store messages only. A killed run restarts; step and tool state are not saved. `RunState.to_json()` could let the gate span processes (not tested).
4. **The custom endpoint works after two SDK-level switches.** These are documented in the Agents SDK, not in agency-swarm's README. Without them: a bare `NotFoundError` and trace uploads to OpenAI.
5. **Compared with plain scripts:** communication flows and `@function_tool` are pleasant, and the REJECT/rewrite loop needed no code. But the install is heavy, deterministic steps still cost model calls, and the gate pushed me into the Agents SDK. A script would be shorter for this linear job.
