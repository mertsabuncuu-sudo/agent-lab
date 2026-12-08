# FoundationAgents/MetaGPT — hands-on

Result: partly works — metagpt 0.8.2 (PyPI, latest tag v0.8.2), Python 3.10.6

## Install

The documented `pip install metagpt==0.8.2` **fails**: the wheel pins `lancedb==0.4.0`, and PyPI no longer offers that version (oldest is 0.14.0). Python 3.11+ is excluded by other pins, so I used 3.10.

What worked:

```
python3.10 -m venv .venv && .venv/bin/pip install --upgrade pip
pip download --no-deps metagpt==0.8.2 -d src        # read Requires-Dist from the wheel METADATA
# drop lancedb, pin agentops==0.3.10 (unpinned agentops sent pip backtracking through opentelemetry for >10 min)
pip install -r reqs-nolancedb.txt                   # 106 s
pip install --no-deps src/metagpt-0.8.2-py3-none-any.whl
```

Time: about 2 min for the working attempt, plus about 12 min lost on the failed attempts. The venv is 1.1 GB (playwright, faiss, grpc, boto3, semantic-kernel and others). A cold `import metagpt` took about 25 s.

## Hello run

I used `pipeline/hello.py`, which is `LLM().aask("hello world")` as in the repo's `examples/hello_world.py`. Config goes in `config/config2.yaml` under `METAGPT_PROJECT_ROOT`, with `api_type: openai`, `base_url: http://127.0.0.1:8799/v1`, `model: gpt-4o-mini` and `stream: false`. Streaming is on by default, so `stream: false` is required for this endpoint. It worked on the first run: 2 calls, 1,166 prompt and 68 completion tokens, as reported by MetaGPT's cost manager. Side effect: on import, MetaGPT writes `metagpt/tools/schemas/*.yml`, `logs/` and `workspace/` into the project root.

## Shared task

`pipeline/glossary.py`, with one `Team` and four `Role`s, each having one `Action`. Messages are routed by `_watch` on `cause_by`:

- **Writer** (`WriteEntry`, model call) watches `UserRequirement` and `DraftRejected`.
- **Checker** (`CheckEntry`, no model) uses difflib similarity against `fixtures/existing.md`. It returns a `Message` with `cause_by=DraftRejected` (which loops back to the Writer) or `cause_by=CheckEntry`.
- **Human gate**: `Role(is_human=True)` runs `HumanApprove`. This is built in: the role's LLM becomes `HumanProvider`, so `_aask()` turns into a blocking `input()`. In the unattended run, stdin receives `approve`.
- **Publisher** (`Publish`) writes `out/roas.md`.

`out/roas.md` was produced. The reject loop was tested with `MAX_SIMILARITY=0.05`: the first draft was rejected, the second passed and was published (2 model calls).

## Numbers

| Measure | Value |
|---|---|
| Install time | ~2 min working path (+~12 min failed attempts); documented command fails |
| Pipeline wall time | 5.0 s inside `team.run` (7.9 s process incl. ~3 s import, warm) |
| Model calls / tokens | 1 call, 812 prompt + 218 completion (MetaGPT cost manager) |
| Glue lines | 80 non-blank lines in `glossary.py` (incl. prompt and 2 test hooks) + 6-line YAML config |
| Resume after kill | no (kill -9 and Ctrl-C leave nothing); partial after an in-process exception |
| Human gate | built in (`is_human=True`); 2 extra lines needed to keep it after resume |

## What a team should know

1. **The pinned release does not install.** `lancedb==0.4.0` is gone from PyPI and `agentops` is unpinned.2. **Errors are swallowed and the exit code is 0.** `Team.run` is wrapped by `serialize_decorator`, which logs the traceback, writes `workspace/storage/team/team.json` and returns `None`. My first run crashed inside an Action and still exited 0.
3. **Resume is narrow and unsafe.** A checkpoint is only written when an `Exception` happens inside `team.run`. After `kill -9`, nothing is saved. After SIGINT, asyncio raises `CancelledError`, which the decorator does not catch, so nothing is saved either. After an exception, `Team.deserialize` plus re-publishing the idea (the same thing the CLI's `--recover-path` does) resumed the Checker, but it also re-ran the Writer (1 extra model call) and asked the gate twice. Worse, **the deserialized human gate silently ran on the LLM** (MetaGPT only logs a warning). The model's reply was not "approve", so the team looped for 10 rounds and published nothing. I fixed it with 2 lines that reset the action's `llm` to `HumanProvider`. After that fix, re-serializing failed with a pydantic `MockValSer` error.
4. **`cause_by` is a full dotted path** (`__main__.WriteEntry`), not the class name. Comparing against `X.__name__` fails silently, so use `any_to_str(X)`.
5. **What was easy:** roles, watches and messages map cleanly onto a pipeline with a reject loop, and the gate needs no custom code in a fresh run. Compared with a plain script, though, you pay for 1.1 GB of dependencies, a slow cold import and failures that exit 0.
