# agentuniverse-ai/agentUniverse — hands-on

Result: works — agentUniverse 0.0.19.1 (PyPI, examples from tag v0.0.19.1), Python 3.10.6

## Install

```
python3.10 -m venv .venv
.venv/bin/pip install --upgrade pip
export PIP_USE_DEPRECATED=legacy-certs
.venv/bin/pip install --timeout 30 --retries 3 agentUniverse==0.0.19.1
```

The install pulls in 191 packages (chromadb, langchain 0.1.20, openai 1.55.3, grpcio, sphinx…) and builds four sdists. A first attempt with default pip settings stalled for 10 minutes and was killed. With `--timeout 30 --retries 3` it took **650 s**.

## Hello run

I ran the first tutorial, `sample_standard_app/intelligence/test/run_demo_agent.py` (two questions in one session, to show memory), on a copy of the sample app. Fixes:

1. **Master examples are ahead of the wheel.** `master`'s sample app crashed at startup with `ModuleNotFoundError: agentuniverse.llm.default.vllm_openai_style_llm`. Fix: use the examples from tag `v0.0.19.1`.
2. **No key or endpoint for the model.** I added a custom LLM YAML (`DefaultOpenAILLM`, `streaming: False`) and pointed `demo_agent.yaml` at it. The URL and key come from `OPENAI_API_BASE` and `OPENAI_API_KEY`.
3. **tiktoken download.** Before every call the agent counts prompt tokens with tiktoken, which downloads its vocabulary on first use from a host this sandbox blocks. Fix: a 5-line LLM subclass that overrides `get_num_tokens` with a len/4 estimate.

After that the demo answered both questions in 21 s. The second answer correctly recalled the first question.

## Shared task

The code is in `pipeline/glossary_app` (an aU app: config.toml + component YAMLs) and `pipeline/run_pipeline.py`.

- **Writer**: an agent defined only in YAML (`writer_agent.yaml`). It uses the built-in `RagAgentTemplate`, and its prompt sits in `profile.instruction`. It needed no Python.
- **Checker**: a `Tool` component (`checker_tool`). It rejects at difflib ratio ≥ 0.6 against any `fixtures/*.md`, and the runner retries the writer up to 3 times. Fed `existing.md` itself, it returned `ok: False, 1.0`. The ROAS drafts scored 0.03.
- **Human gate**: aU has no human-in-the-loop primitive. The source has no `interrupt`, `approval` or `human_input`. The gate is a plain function in the runner (`input()`, or `AUTO_APPROVE=1`). Answering `n` on stdin left `out/roas.md` untouched.
- **Publisher**: a `Tool` component (`publisher_tool`) that writes `out/roas.md`.
- The four steps are chained in plain Python in the runner. The graph `Workflow` targets the difizen UI and has no pause node either.

`out/roas.md` **was produced**: definition, worked example ($22,500 / $5,000 = 4.5), three related terms.

One more fix: with no `[DB] system_db_uri`, aU puts its SQLite DB under `<project root>/intelligence/db`. Here the root resolved to a folder above the app that we can't write to, so I set the URI.

## Numbers

| Measure | Value |
|---|---|
| Install time | 650 s (second attempt; first stalled) |
| Pipeline wall time | 3.22 s excl. gate (second run: 4.85 s) |
| Model calls | 1 per pipeline run (writer); the checker makes none. Tokens: see the endpoint log, aU did not print them |
| Glue lines | 114 non-blank: 58 Python (runner 37, tools 16, LLM shim 5) + 56 YAML/TOML |
| Resume after kill | no — killed with SIGKILL during the writer call (the checker takes milliseconds); the restart ran from scratch and made a new draft |
| Human gate | custom code |

## What a team should know

1. **Config-first works well for single agents.** The writer is 18 lines of YAML with no code. Swapping models means changing a name, and memory worked out of the box.
2. **No orchestration state.** aU has no checkpointing, no resume and no pause or approval node. With a human gate, the control flow is the same Python you'd write without it. Here it does not beat plain scripts.
3. **Air-gapped and locked-down hosts need fixes.** Token counting downloads the tiktoken vocabulary at runtime, and the default DB path can land outside your app dir. Both fail at runtime, not at install.
4. **Heavy install, pinned to old libraries.** It pins langchain 0.1.x and openai 1.55.3, warns about mixing pydantic v1 and v2, and takes about 11 minutes and 191 packages. Expect conflicts when you embed it in an existing app (not verified).
5. **Use examples from the release tag.** `master` examples import classes that are missing from the PyPI release, and the startup scan imports every component, so one stale YAML breaks the app.
