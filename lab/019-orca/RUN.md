# stablyai/orca — hands-on

Result: does not work (in this sandbox) — Orca 1.4.320 (GitHub release `Orca-1.4.320-arm64-mac.zip`, latest per `latest-mac.yml`, released 2026-12-23), macOS arm64

## Install

Orca is an Electron desktop IDE; the `orca` CLI ships inside the app bundle. The documented install (DMG or `brew install --cask stablyai/orca/orca`) does not work here: brew writes outside the folder, and `hdiutil attach` fails with "device not configured". I used the release's auto-update zip:

```
curl -sL -o dl/orca.zip https://github.com/stablyai/orca/releases/download/v1.4.320/Orca-1.4.320-arm64-mac.zip
# sha512 checked against latest-mac.yml: match
ditto -x -k dl/orca.zip app
HOME=$PWD/home app/Orca.app/Contents/Resources/bin/orca --version   # 1.4.320
```

Time: 19 s for download plus extract (338 MB zip). I read the docs from a partial source tarball.

## Hello run

The smallest documented check is `orca status --json`. It ran and reported `runtime: not_running`, which is correct. Every orchestration command needs a running Orca runtime: the desktop app or the headless `orca serve`. I could not start one:

1. `ORCA_SERVE_RUNTIME=orcad orca serve --bind 127.0.0.1 --no-pairing` (with `ORCA_USER_DATA_PATH` set to a folder inside the workdir). orcad wants an official Node 24.22.3 binary and downloads it from nodejs.org, which is blocked. After 4 retries it falls back to the Electron server.
2. Electron fallback: "Failed to create socket directory" (Chromium process singleton). Serve then exits with code 3 and a misleading "Another Orca instance is already running". Not verified: I think Chromium uses the system per-user temp dir, which the sandbox denies.
3. Fix attempt: npm `node-bin-darwin-arm64@24.22.3` holds a `bin/node` whose SHA-256 matches Orca's pinned `executableSha256` (`ba70…e854`). I copied it into the staged slot (`orcad-artifacts/darwin-arm64/…/bin/node`). Serve still tried the download and failed the same way. Not verified: Orca seems to require the official .tar.gz itself. Its error names `NODEJS_ORG_MIRROR` or an offline archive as the fix; neither was available here.

No model call was made. The local endpoint was never used. Orca has no model setting of its own. Models come from the worker CLI's own config (for example OpenCode with a custom OpenAI-compatible provider). That path is not verified here.

## Shared task

Not run. `out/roas.md` was not produced. The planned mapping, from `cli/orchestration.mdx`, is in `pipeline/run.sh` (not executed):

- **Run** (`run-create`): one pipeline run, the coordinator's inbox.
- **Writer / Checker / Publisher**: three **Tasks**. Each is run by a supervised **worker** (`worker-start --agent opencode`), which reports back with `send --type worker_done`.
- **Checker reject**: the Checker's `worker_done` body says PASS or REJECT. The coordinator script branches on it.
- **Human gate**: a built-in **decision gate** (`gate-create --task <publisher>`, then `gate-resolve`) blocks the Publisher task until it is resolved. A person can resolve it from the CLI or app. The unattended run resolves it with `yes`.

## Numbers

| Measure | Value |
|---|---|
| Install time | 19 s (zip + extract); brew/DMG path not possible here |
| Pipeline wall time | not measured (runtime never started) |
| Model calls / tokens | 0 |
| Glue lines | 20 lines of shell in `pipeline/run.sh`, unexecuted |
| Resume after kill | not tested. The docs describe durable Run/Task/Dispatch records and `--retry-of`. Not verified |
| Human gate | built in (decision gates, `orchestration ask`), per docs. Not verified |

## What a team should know

- Orca is an agent IDE that drives other agent CLIs in terminals and worktrees. It is not an embeddable orchestration library. Each "step" is a whole coding agent (OpenCode, Codex, Claude Code), so even a tiny pipeline like this one starts a full agent session per step.
- The headless runtime (`orca serve`) needs either an Electron desktop login session or a Node 24.22.3 downloaded from nodejs.org, with a pinned hash. On locked-down or offline hosts you must set `NODEJS_ORG_MIRROR` or pre-place the official archive. Plan for this in CI.
- Orchestration is marked **Experimental** and has to be switched on in Settings. Legacy commands (`orchestration run`, `coordinator-start`) do nothing now. Expect the CLI to keep changing.
- On paper the primitives fit this job well: tasks with dependencies, decision gates as a built-in human pause, and inbox messages for the reject loop. A plain script beats it here, though, because it needs no desktop runtime and no per-step agent CLI.
