# kyegomez/swarms — hands-on

Result: works — swarms 18.0.0 (PyPI; pulls litellm 1.76.1, openai 3.65.0), Python 3.10.6

## Install

```
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
export PIP_USE_DEPRECATED=legacy-certs
.venv/bin/pip install "swarms==18.0.0"
```

27 s for the pip upgrade and install. swarms pulls about 90 packages (litellm, mcp, opentelemetry, huggingface-hub, tokenizers, uvicorn), which is heavy for an agent loop. Telemetry is off by default (checked in `swarms/telemetry/otel.py`).

## Hello run

I ran the README Quickstart (`pipeline/hello.py`) with only the model name changed (`gpt-4o-mini` for `gpt-5.4`). `OPENAI_BASE_URL` and `OPENAI_API_KEY` in the environment were enough; litellm picked them up. No fixes needed. It took about 47 s.

Two surprises:
- `max_loops="auto"` runs an "Autonomous Loop" (Planning, Execution, Summary phases): several model calls and 825 lines of boxed console output for one question. I did not count the calls.
- `interactive=True` never showed its `You ❯` prompt; the auto loop ran to the end without reading the `exit` I piped on stdin.

## Shared task

`pipeline/glossary.py` is a single `SequentialWorkflow` with four members:

1. **Writer**: a swarms `Agent` (`max_loops=1`), pointed at the endpoint with `llm_base_url` / `llm_api_key`.
2. **Checker**: a plain class with `name` and `run(task)`; the workflow wraps any such object. It returns `REJECT` if difflib similarity to `fixtures/existing.md` is above 0.6. My first Checker was an LLM `Agent`; it rejected a correct ROAS draft as too similar to CTR, so I made it deterministic.
3. **HumanGate**: a plain member that prints the draft and blocks on `input("Publish? [y/N]")` (`AUTO_APPROVE=1` skips it here). It raises `SystemExit` on a Checker REJECT or a "no". Tested: answering `n` published nothing.
4. **Publisher**: a plain member that writes `out/roas.md`.

Plain members receive the shared conversation flattened into one string (`"Writer: …\n\nChecker: …"`), so my code splits it to find the draft. `out/roas.md` was produced: definition under 60 words, worked example ($12,500 ÷ $2,500 = 5.0), three related terms.

## Numbers

| Measure | Value |
|---|---|
| Install time | 27 s (pip upgrade + install) |
| Pipeline wall time | 3.0–4.8 s over 6 runs (gate wait excluded) |
| Model calls / tokens | 1 Writer agent per run; `writer.usage` reported 659 input + 220 output = 879 tokens (endpoint log has the authoritative count) |
| Glue lines | 53 non-blank lines in `pipeline/glossary.py` (58 total), prompts included |
| Resume after kill | no |
| Human gate | custom code |

Resume test: `kill -9` while waiting at the gate (after step 2), workflow `autosave=True`. The killed run left only an empty folder under `agent_workspace/`; the restart began from scratch and called Writer again. Autosave writes `conversation_history.json` only when a run finishes.

## What a team should know

- **Custom endpoints are easy.** Any OpenAI-compatible endpoint works through env vars or the `llm_base_url` / `llm_api_key` arguments on `Agent`, because litellm sits underneath. `Agent.usage` gives summed token counts with no extra setup.
- **Non-LLM steps are cheap to add, but they get text, not state.** Any object with `.name` and `.run(task)` can be a workflow member. However, it receives a flattened transcript string, so reading another step's output means parsing `"Writer: …"` prefixes. A plain script would pass variables instead.
- **There is no human-in-the-loop or branching in SequentialWorkflow.** I found no approval or pause concept in `swarms/structs` (I grepped for human/HITL). A rejection can only stop the run by raising; nothing loops back to Writer. `Agent(interactive=True)` is a chat REPL, not an approval gate.
- **There is no crash recovery.** Autosave runs at the end, not per step, so a killed run starts over and pays for the model calls again. You would add your own checkpointing.
- **The defaults are chatty and expensive.** The README's `max_loops="auto"` makes several calls for one question. My Writer's 659 input tokens look much larger than its short system prompt plus task, which suggests swarms adds its own prompt text (not verified). Pin `max_loops=1` for production steps. For this 4-step linear job, swarms added little over a plain script apart from the Agent wrapper.
