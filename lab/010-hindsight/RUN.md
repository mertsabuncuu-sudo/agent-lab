# hindsightai/hindsight — hands-on

Result: does not work (in this sandbox) — hindsight-all 1.3.1 (hindsight-api-slim 1.3.1, hindsight-client 1.3.1, pg0-embedded 0.18.1), Python 3.12.16

## Install

Hindsight needs Python >= 3.11 and only 3.10 was on the machine, so Python 3.12 came from `uv`:

```
python3.10 -m venv .boot && .boot/bin/pip install -U pip uv
UV_PYTHON_INSTALL_DIR=./.uv-python .boot/bin/uv python install 3.12
.uv-python/cpython-3.12*/bin/python3.12 -m venv .venv
.venv/bin/pip install "hindsight-all==1.3.1"   # embedded server + client, the README's "no server" path
```

The install took 229 s; the venv is 2.7 GB (torch, sentence-transformers for local embeddings and reranking).

## Hello run

I used the README's "Python Embedded" example (`HindsightServer` plus `HindsightClient`, retain then recall) with `llm_provider="openai"`, `llm_base_url="http://127.0.0.1:8799/v1"`. It never got as far as a model call.

1. **Local models need Hugging Face.** The default embeddings (`BAAI/bge-small-en-v1.5`) and reranker (`hindsight-ai/hs-rerank-1`) download from huggingface.co, and that host is blocked here. The local endpoint has no embeddings API. Fix: `HINDSIGHT_API_EMBEDDINGS_PROVIDER=tei` pointed at a 30-line local stub that serves TEI's `/info` and `/embed` with hashed bag-of-words vectors (`stub/fake_tei.py`, not semantic) plus `HINDSIGHT_API_RERANKER_PROVIDER=rrf`.
2. **Startup timeout is too short and hides errors.** `HindsightServer.start()` waits 30 s, and the only error it prints is "Server failed to start within 30.0 seconds". Fix: call `start(timeout=240)` and use `log_level="info"`, which shows the real error.
3. **Blocker: embedded PostgreSQL cannot start.** pg0 downloads PostgreSQL 18.7 into `~/.pg0` (I pointed HOME at a local folder). `initdb` then fails with `FATAL: could not create shared memory segment: Operation not permitted`, `shmget(key=…, size=56, 03600)`. The Homebrew `initdb` fails the same way, so the cause is the sandbox's SysV shared-memory restriction, not Hindsight. The bare-metal `hindsight-api` command also fails at startup. (same pg0; full traceback not checked). The only storage backends are PostgreSQL+pgvector and Oracle, with no SQLite fallback, so nothing that needs the server could run.

## Shared task

Hindsight is a memory layer (banks; retain, recall, reflect), not an orchestrator. Mapping in `pipeline/glossary.py`:

- **Seed**: `create_bank` with a mission, then `retain` each fixture page with a `document_id` so re-runs upsert.
- **Writer**: `reflect`, Hindsight's LLM answer grounded in the bank's memories, asked for the page and told not to reuse existing wording.
- **Checker**: `recall` with the draft as the query, then Jaccard word overlap against the hits. A score above 0.5 rejects. Hindsight has no "too similar" verdict of its own.
- **Human gate**: plain `input()`, auto-approved when `AUTO_APPROVE=1`. Custom code.
- **Publisher**: writes `out/roas.md`, then `retain`s the published page so later runs see it.
- **Resume**: a JSON checkpoint (`out/state.json`) where finished steps are skipped. Custom code.

The pipeline stopped at its first call: `Cannot connect to host 127.0.0.1:8888`, because no server could be started. **`out/roas.md` was not produced.**

## Numbers

| Measure | Value |
|---|---|
| Install time | 229 s for `pip install hindsight-all==1.3.1` (plus about 1 min to get Python 3.12 via uv) |
| Pipeline wall time | not measured (server could not start) |
| Model calls / tokens | 0 (no call reached the endpoint) |
| Glue lines | 52 non-blank, non-comment lines in `pipeline/glossary.py` (plus a 30-line embeddings stub that only this sandbox needed) |
| Resume after kill | not tested. Resume would be our own checkpoint code; Hindsight's bank does persist in Postgres |
| Human gate | custom code (Hindsight has no pause or approval concept) |

## What a team should know

- **It is memory, not orchestration.** Steps, gate, retries and resume stay in your code. It fits the Checker lookup and gives the Writer context via `reflect`.
- **Heavy runtime for a small job.** PostgreSQL with pgvector (pg0 downloads a full Postgres), a 2.7 GB venv, and Hugging Face downloads on first start. Locked-down hosts must set `tei`/`openai` embeddings and `rrf` reranking explicitly.
- **It runs only where Postgres can run.** No SQLite fallback: a host that blocks SysV shared memory cannot run it at all.
- **The embedded server is hard to debug.** `HindsightServer.start()` reports only a timeout; the real error shows only with `log_level="info"`.
- **The custom-endpoint story looks good on paper (not verified end to end).** It has an `openai` provider with `llm_base_url`, and the TEI embeddings provider accepted a minimal compatible stub.
