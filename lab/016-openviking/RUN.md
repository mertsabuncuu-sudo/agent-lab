# volcengine/OpenViking — hands-on

Result: partly works — openviking 0.5.9 (PyPI, latest tag v0.5.9; openviking_sdk 0.1.24), Python 3.10.6, local server mode

## Install

```
python3.10 -m venv .venv && . .venv/bin/activate && pip install -U pip
pip install openviking==0.5.9
```

pip install: 143 s. The docs use `uv tool install openviking` and `openviking-server init`. uv was absent, so I wrote `ov.conf` by hand. The server was healthy 8 s after `openviking-server --config ./ov.conf`.

OpenViking needs an embedding model as well as a VLM. The local endpoint has no embeddings, and the default local GGUF model downloads from huggingface.co (blocked). I wrote a test double, `pipeline/embed_stub.py`: a 22-line `/v1/embeddings` server that returns hashed bag-of-words vectors. The VLM uses the local endpoint through `provider: openai` and `api_base`, with no changes. **Similarity scores below come from this lexical stub, not real embeddings.**

## Hello run

The hello run was `examples/quick_start.py`: import the README, then ls, glob, read, abstract, overview and `find`.

- Break: it imports a raw.githubusercontent.com URL, which is blocked here, and the server rejected it. Fix: pass the local `repo/README.md` path instead.
- Then it ran in 21 s. The README became a directory tree with LLM abstracts and overviews, and `find` returned ranked URIs.
- Sharp edge: a first server with a wrong embedding port still started and reported healthy. It only logged EMBEDDING_WORK_FAILED and opened a circuit breaker.

## Shared task

OpenViking is a context database. It has no steps, checkpoints or approval primitive. The mapping:

- **Writer**: a plain OpenAI SDK call (OpenViking has no LLM-step API). The draft is saved with `client.write()` under `viking://resources/glossary_runs/roas/`.
- **Checker**: `existing.md` is imported once with `add_resource` (`setup_fixtures.py`). The checker runs `client.find(query=draft, target_uri=viking://resources/glossary)` and rejects at a score of 0.85 or higher, with up to 3 writer attempts. A verbatim copy of the existing page scored 1.0. The ROAS drafts scored 0.71 to 0.76.
- **Human gate**: custom code. `human_gate()` prints the draft and blocks on `input()`; `AUTO_APPROVE=1` skips the prompt. Approval is stored in OpenViking. Answering "no" exited without publishing (verified).
- **Publisher**: writes `out/roas.md` and indexes the page into the glossary for future checks.

`out/roas.md` was produced. Resume is my own code: steps whose state file exists in OpenViking are skipped. I ran `kill -9` during the checker. The restart reused the saved draft (no new writer call), ran the checker and published.

## Numbers

| Measure | Value |
|---|---|
| Install time | 143 s (pip) + 8 s server start |
| Pipeline wall time (gate excluded) | 19.0 s clean; 7.7 to 12.6 s resumed |
| Model calls / tokens | 1 writer call per clean run. OpenViking also calls the VLM to summarize each write (fixture import: 9,279 tokens per its telemetry). Totals: see the runner's endpoint log |
| Glue lines | 74 non-blank (plus 22 for the sandbox-only embedding stub) |
| Resume after kill | yes (custom state code, OpenViking as store) |
| Human gate | custom code |

## What a team should know

1. **Not an orchestrator.** OpenViking stores and retrieves agent context: resources, memory, sessions and skills. You write the pipeline, the gate and the resume logic yourself. Compare it with memory and RAG layers, not workflow engines.
2. **Embeddings are mandatory and fail quietly.** The zero-config default downloads a model at runtime, which breaks air-gapped installs. A bad embedding config keeps `/health` green while index jobs fail and retry.
3. **Every write costs LLM tokens.** Writes produce L0/L1 summaries with the VLM. One 6-line page cost about 9.3k tokens and took 6.6 s. The checker sometimes matched the generated `.overview.md` rather than the page itself. Telemetry is good: token counts for each stage come back in the response.
4. **SDK sharp edges.** `initialize()` must be called explicitly ("Client is not initialized"). `write(mode="create")` rejects extensionless files.
5. **Versus plain scripts:** OpenViking wins on a ready similarity check scoped by URI over a growing corpus, with published pages indexed right away. The `viking://` filesystem also makes a good durable resume store. It loses on weight: for one-file checks it needs a server, two model configs and summary tokens on every write.
