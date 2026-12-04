# camel-ai/camel — hands-on

Result: partly works (camel-ai 0.2.90, Python 3.10)

## Install

```
python3 -m venv .venv && .venv/bin/pip install --upgrade pip   # ~5 s
.venv/bin/pip install camel-ai==0.2.90                          # 17 s
.venv/bin/pip install "mcp<2"                                   # 2 s, fix below
```

About 25 s in total. The endpoint is set through env vars that CAMEL documents: `OPENAI_API_BASE_URL`, `OPENAI_API_KEY`.

## Hello run

I ran the README "Starting with ChatAgent" example (`pipeline/hello.py`) without its DuckDuckGo tool, since that host is unreachable here. It took three fixes:

1. `ImportError: cannot import name 'FastMCP' from 'mcp.server'`. camel-ai requires `mcp>=1.3.0` with no upper bound, so pip installed mcp 2.3.0. Fix: `pip install "mcp<2"`. Any fresh install today should hit this.
2. `PermissionError: '/tmp/earth_science'`. Importing `camel.agents` loads every toolkit, and one of them runs `mkdir` on a hard-coded `/tmp` path at import time. Fix: one-line venv patch to use `tempfile.gettempdir()`.
3. `ChatAgent()` downloads a tiktoken file from a blocked host while it is being constructed. Fix: pass the documented `token_counter=` argument with an 8-line approximate counter (`pipeline/offline_counter.py`).

After these fixes both turns answered correctly (4,607 tokens on turn 2).

## Shared task

`pipeline/glossary.py`: a `Workforce` in `WorkforceMode.PIPELINE`, with three `add_single_agent_worker` workers chained by `pipeline_add(...).pipeline_build()`.

- **Writer**: a tool-less `ChatAgent`. It worked in every run.
- **Checker**: a `ChatAgent` with `FunctionTool(check_similarity)`, a difflib ratio against `fixtures/existing.md` that rejects at 0.6 or above. ROAS scored 0.03 to 0.05.
- **Human gate**: `HumanToolkit().ask_human_via_console()` blocks on `input()` inside the `publish` tool, and stdin supplies `approve`. CAMEL has no "wait for a human" pipeline step. Workforce `pause()`/`resume()` needs a second thread, and HumanToolkit called by the agent depends on the model choosing to ask. So the gate sits in tool code, where it cannot be skipped.
- **Publisher**: `FunctionTool(publish)` writes `out/roas.md`.

Run 5 produced a correct `out/roas.md`. I later deleted it by mistake while resetting for a clean rerun, and the three runs after that failed at the Checker. **`out/roas.md` is not in the folder.**

The root cause, seen in CAMEL's model logs: every worker must return `TaskResult` JSON. After a tool call, the model often replies in prose or without the JSON wrapper. The step is then marked failed and retried 3 times, and PIPELINE mode continues anyway. Native `response_format` (`use_structured_output_handler=False`) failed the same way. Tools that return the JSON themselves got one run through.

## Numbers

| Measure | Value |
|---|---|
| Install time | ~25 s |
| Pipeline wall time | ~25 s for the run that published; failing runs 34 to 62 s, one 218 s (a single model call took 3 min) |
| Model calls / tokens | failed run 7: 12 logged calls, 31,239 prompt + 4,220 completion (CAMEL log files; retries may be under-logged, not verified) |
| Glue lines | 67 + 8 (non-blank, non-comment) |
| Resume after kill | no. SIGKILL during the Checker; the restart began again at the Writer. Snapshots are in memory only |
| Human gate | custom code (HumanToolkit prompt inside a tool) |

## What a team should know

- **Pin `mcp<2` yourself.** The current release fails to import on a clean install. Importing `camel.agents` also has side effects (a `/tmp` mkdir, and a tiktoken download when an agent is constructed), so locked-down containers need workarounds.
- **Hidden model calls and strict JSON.** Even PIPELINE mode makes a coordinator call to assign tasks and a quality-scoring call per step. Tool-using workers broke the required `TaskResult` JSON in most runs here, and not deterministically: one success in five attempts.
- **Failed steps do not stop the pipeline.** After 3 retries the next step runs anyway, so downstream agents must check the result themselves.
- **Retries plus side-effecting tools are dangerous.** A re-run Publisher step asked the gate again. Once stdin hit EOF, the agent called `publish` in an unbounded loop until I killed it. I needed `max_iteration=4` and an idempotent `publish`.
- **Compared with a plain script:** a single `ChatAgent` + `FunctionTool` is pleasant (a docstring is enough to make a tool). For a fixed 4-step job with a gate and resume, a plain script is shorter and deterministic. CAMEL provides neither persistence nor a built-in gate.
