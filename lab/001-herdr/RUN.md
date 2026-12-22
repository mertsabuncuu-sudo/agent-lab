# herdrdev/herdr — hands-on

Result: does not work (in this sandbox) — herdr 0.9.5 (GitHub release binary, latest per `distribution/latest.json`), macOS arm64

## Install

The documented `curl -fsSL https://herdr.dev/install.sh | sh` failed because herdr.dev is blocked here (403). I used the release asset that the installer resolves:

```bash
curl -fsSL https://github.com/herdrdev/herdr/releases/download/v0.9.5/herdr-macos-aarch64 -o bin/herdr
shasum -a 256 bin/herdr   # matches latest.json
chmod +x bin/herdr && bin/herdr --version   # herdr 0.9.5
```

The download took ~1 s, and under 1 min in total. It is a single Rust binary. Herdr honors `XDG_CONFIG_HOME`, `XDG_STATE_HOME`, `XDG_RUNTIME_DIR` and `HOME`, so I pointed them into the work folder.

## Hello run

Herdr is a terminal multiplexer for coding agents. A server owns PTYs, and the CLI drives panes over a Unix socket. It never calls a model itself, so it has no `base_url` setting; only the processes inside its panes use the endpoint. The smallest documented flow is: start the server, then `workspace create`, `pane run` and `pane wait-output`.

- `herdr --session lab server` exited at once with `Error: Os { code: 1, kind: PermissionDenied, message: "Operation not permitted" }`. The server log was empty.
- I checked the cause from Python, outside herdr. Binding a Unix socket and calling `os.openpty()` both fail with `Operation not permitted` in this sandbox, and herdr needs both.
- The docs show no TCP mode and no mode without a PTY.
- Client commands return `server_not_running`. Only `--version`, `--help`, `--default-config` and `--skill` work.

This is a sandbox limit, not a verified herdr defect.

## Shared task

I wrote the pipeline against the documented CLI. It never ran under herdr.

- **Writer, Checker, Publisher** are plain processes (`pipeline/steps.py`). `run.sh` starts each one in a headless workspace pane with `pane run`, then blocks on `pane wait-output --regex "STEP <name> OK|REJECTED|Error"`. Checker rejects drafts with `difflib` similarity ≥ 0.6 to `fixtures/*.md`.
- **Human gate**: the gate step prints the draft and blocks on `input("APPROVE? [y/N]")` in the pane. `run.sh` waits for that prompt. A person can `herdr session attach glossary` and type `y`. Unattended, `pane send-text y` plus `send-keys enter` approves.
- Herdr's built-in `blocked` state only detects the dialogs of recognized agent CLIs (Claude Code, Codex, OpenCode, …), not plain scripts.

To check the glue, I ran the steps directly, without herdr, into `scratch/`. Writer made 1 call (4017 prompt + 235 completion tokens), Checker scored 0.066 similarity, and the gate accepted a piped `y`. That took 3 s. **`out/roas.md` was not produced.**

## Numbers

| Measure | Value |
|---|---|
| Install time | ~1 s download, under 1 min total (release binary, not the official installer) |
| Pipeline wall time | not measured under herdr; steps alone: 3 s |
| Model calls / tokens | standalone Writer only: 1 call, 4252 tokens |
| Glue lines | 56 (run.sh 20, steps.py 36; no blanks or comments) |
| Resume after kill | not tested. The README says pane processes do not survive a server restart; only our skip-if-file-exists glue would resume |
| Human gate | custom code (`input()` + `wait-output`); built in only for recognized agent UIs |

## What a team should know

1. **Category mismatch.** Herdr is a runtime for interactive coding-agent CLIs, not a workflow engine. It has no step graph, checkpoints, model client or token accounting; pipeline logic stays in your scripts.
2. **It needs PTYs and a local Unix socket.** Locked-down CI or sandboxes that forbid either cannot run it. The failure is a bare `PermissionDenied` with no path and an empty log, which is hard to diagnose.
3. **The CLI is scriptable.** It has JSON output, stable IDs, `--no-focus` headless workspaces, and waits with timeouts. A bash driver is ~20 lines (not verified at runtime).
4. **Gates work well only for supported agents.** `agent wait --until blocked` catches approval prompts of tools like Claude Code or Codex. For your own scripts you fall back to text matching, and `wait-output` also matches text already on screen, so pick unique markers.
5. **Compared with plain scripts:** here a plain script is simpler. Herdr pays off when steps are long-lived interactive agents people attach to and answer.
