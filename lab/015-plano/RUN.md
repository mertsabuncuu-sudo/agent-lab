# katanemo/plano — hands-on

Result: does not work (in this sandbox) — planoai 0.4.40 (PyPI, latest tag 0.4.40; Envoy v1.37.8, brightstaff + WASM 0.4.40), Python 3.10.6, native mode

## Install

```
python3.10 -m venv .venv
.venv/bin/pip install planoai==0.4.40        # 11 s
HOME=./home planoai up <config>               # first run downloads Envoy, WASM, brightstaff to ~/.plano
```

pip was clean. The first `planoai up` died after 3 s printing only `Aborted.`. Calling the download functions directly showed `EOFError: Compressed file ended before the end-of-stream marker` (Envoy twice, WASM once). `_download_file` stops at the first empty 64 KB read and never compares the bytes received to Content-Length. In the same sandbox, curl got the full 17 149 548 bytes. Fix: I fetched the four release assets with curl into `~/.plano/bin` and `~/.plano/plugins` and wrote the `*.version` files, so the CLI used them as its cache (~1 min).

## Hello run

I used the quickstart model-proxy config: a model listener on port 12000 and `openai/gpt-4o-mini` with `base_url` pointing at the local endpoint. `planoai up` started in 2 s. Every completion through it returned HTTP 500 `shim: Expecting value`. I reproduced this directly: the local endpoint fails on `Transfer-Encoding: chunked` request bodies, and Plano/Envoy forwards bodies chunked. The fix is `pipeline/relay.py`, a 25-line relay that removes the chunking. Tested alone with a chunked request, it worked.

I could not re-run Plano behind the relay. `up` leaves brightstaff and Envoy running as daemons. Because they were started from an earlier shell command, the sandbox would not let me stop them: `planoai down` said "No Plano instance was running" and `kill` was denied. Plano's ports are fixed (9091, 9092, 10000–12001, 9901), so each new instance hit `AddrInUse`. `planoai up` still printed "✓ Plano is running!" because its health check reached the old instance.

## Shared task

The code is in `pipeline/` and has not been run end to end.

- **Writer**: one chat completion through Plano's model listener (`run.py`).
- **Checker**: a Plano **output filter** on the model listener. `checker.py` is a plain HTTP service that compares the draft to `fixtures/existing.md` with difflib, returns 409 to reject and 200 to pass. Plano fails closed. Tested alone: a ROAS draft got 200 and the CTR page got 409.
- **Human gate**: Plano has no pause concept, so this is custom `input()` code in `run.py`, auto-approved with `AUTO_APPROVE=1`.
- **Publisher**: `run.py` writes `out/roas.md`.

`out/roas.md` was **not produced**. The run reached the orphaned gateway (no relay) and got HTTP 500. The endpoint log shows no call that went through Plano.

## Numbers

| Measure | Value |
|---|---|
| Install time | 11 s pip + ~1 min manual binary fetch |
| Pipeline wall time | not measured (no successful run) |
| Model calls / tokens | 0 through Plano; the 5 calls logged today were direct diagnostics |
| Glue lines | 66 (run.py 25, checker.py 21, config 20) + 25 sandbox relay |
| Resume after kill | not tested; Plano keeps no pipeline state (docs, not verified) |
| Human gate | custom code |

## What a team should know

1. Plano is a data plane (Envoy plus a Rust sidecar), not a workflow engine. Step order, pauses and resume stay in your code. For a linear four-step job it adds a proxy without removing any glue.
2. Output filters are the best fit here. A 4xx check that fails closed and never returns the rejected text to the caller keeps "no duplicates" enforced outside the app, and filters can be written in any language.
3. Native mode downloads about 120 MB on first `up`, with no size check, and a truncated download shows only `Aborted.`. In CI, pre-seed `~/.plano`.
4. `up` runs as a daemon on fixed ports and reports healthy even when another instance already holds those ports. Run one instance per host and supervise it yourself.
5. Upstreams receive chunked request bodies. Check that self-hosted OpenAI-compatible servers accept them.
