# HKUDS/DeepCode — hands-on

Result: partly works — deepcode-hku 2.5.0 (PyPI, latest tag v2.5.0), Python 3.12.16 via uv

## Install

```
uv tool install --python 3.12 deepcode-hku==2.5.0   # 10 s, uv fetched CPython 3.12.16
deepcode init                                       # 1 s, state in $DEEPCODE_HOME
export LOCAL_KEY=sk-local
deepcode provider set local --adapter openai_compat --protocol openai_chat \
  --api-base http://127.0.0.1:8799/v1 --api-key-env LOCAL_KEY --catalog manual --model gpt-4o-mini
deepcode provider test local --model gpt-4o-mini    # 4 s, "ready"
```

About 15 s in total. The package needs Python 3.12 or newer. `DEEPCODE_HOME` keeps all state out of `~/.deepcode`.

## Hello run

The guide's `greet(name)` task, via `deepcode exec` in an empty folder.

1. `Project is untrusted` error. Fix: add `--trust`.
2. `Error calling LLM: Chat stream ended before its terminal event`. The runtime always streams (`streaming=True` is hard-coded in the App Server session factory), with no setting to turn it off, and the endpoint cannot stream. Fix: `pipeline/sse_shim.py` (44 lines), a local proxy that calls the endpoint without streaming, replays the reply as SSE and logs token usage. This is a workaround, not pipeline glue.
3. In the default Ask mode, both `write` calls were denied. The run still printed `status=completed` and **exited 0**, with no files written. Fix: `--access full-access`.

Then: both files written, 4 tests OK, 12 s.

## Shared task

The four steps map onto DeepCode's own concepts:

- **Writer + Checker = one durable Goal** (`deepcode loop`). The Checker, `pipeline/check.py`, is passed as `--check`; DeepCode runs it on every completion claim and a non-zero exit sends the claim back. It fails on difflib similarity above 0.50 against `fixtures/existing.md`, a definition of 60+ words, no numeric example, or not exactly three related terms.
- **Human gate + Publisher = durable tool approval on one Turn.** The Publisher runs as `deepcode exec --access ask --detach`. Its `write` to `out/roas.md` becomes a pending entry in `deepcode approvals list --json` with the exact file content, and the Turn waits until `deepcode approvals approve <id>`. The script prints the draft, then auto-approves.
- `pipeline/loop.yaml` describes the same graph in DeepCode's workflow format. `loop-spec validate/plan` accepts it, but the format is a documented **preview that runs nothing**, so `run.sh` wires the steps by hand.

`out/roas.md` was produced (checker similarity 0.12).

## Numbers

| Measure | Value |
|---|---|
| Install time | ~15 s (uv install 10 s + init + provider setup) |
| Pipeline wall time | 31–33 s (2 clean runs), gate time ~0–1 s |
| Model calls / tokens | 7 calls; 83,009 in / 4,285 out and 83,102 in / 3,606 out (counted by the shim) |
| Glue lines | 36 (run.sh 19 + check.py 17); not counted: loop.yaml 22 (documentation only), SSE shim 44 |
| Resume after kill | partly: yes for the Goal, no for `run.sh` |
| Human gate | built in (approvals), plus a 1-line poll loop in the script |

On resume: I sent SIGKILL to `run.sh` and its `deepcode loop` client after the draft appeared. The Goal kept running in the background service, and `deepcode loop --resume <session>` returned "Goal complete" with no new tokens. `run.sh` itself starts over. The sandbox blocked killing the service, and `deepcode service stop` came after the turn had finished, so a crash mid-turn is not verified.

## What a team should know

- **It is a coding agent, not a workflow engine.** `loop-spec` validates but does not run, so step order lives in your shell script. Each call carries about 12k prompt tokens (system prompt plus tools): 83k tokens for one 80-word page, far more than a plain one-call script.
- **The approval queue is a good gate.** It is durable, CLI-driven, shows the exact tool arguments, and can be approved from another process. It lists every Session, so filter by `threadId`; my script takes the first pending one, which is unsafe alongside other work.
- **Goal `--check` is a clean checker hook** that the agent cannot skip.
- **A non-interactive Ask run exits 0 after its writes were denied.** Check for the output, not the exit code.
- **Streaming is required.** Endpoints without SSE fail with a vague "stream ended" error, while `provider test` still says "ready".
