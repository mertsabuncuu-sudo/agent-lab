# pingdotgg/t3code — hands-on

Result: works — t3 0.1.17 (npm, latest; self-contained runtime from the GitHub release), driving opencode-ai 1.19.6, macOS arm64

## Install

```sh
npm install t3@0.1.17            # 0.3 s, a 28 KB launcher
npx t3 --version                 # 10.5 s, downloads the checksummed runtime (447 MB on disk)
npm install opencode-ai@1.19.6   # 3.1 s, the agent T3 Code drives
```

T3 Code has no model client of its own. It needs an installed coding agent, so the custom endpoint is set in the agent's config (`pipeline/opencode.json`).

## Hello run

`t3 serve`, `t3 project add .`, then `t3 thread start . "Say hello in five words." --wait --json`. It answered on the first try in 5.9 s, with 2 model calls (title and answer).

Setup needed first:

1. OpenCode is off by default. `settings.json` enables it, makes it the default and title model, and turns on `workflowsEnabled` (a Labs feature).
2. OpenCode always streams and the local endpoint does not, so a small adapter replayed the JSON as SSE. This is an environment shim, not glue.

## Shared task

T3 Code's **workflows** are durable TypeScript functions, and `pipeline/glossary.ts` is one:

- **Writer:** `agent("writer-1", { brief, returns })`, a normal agent thread that must submit data matching a schema.
- **Checker:** a second `agent` that reads `fixtures/existing.md` and returns `{ approved, reason }`. A rejection goes back to the writer once, in a plain `for` loop.
- **Human gate:** `ask("publish", …)`. The run waits with the draft attached; `run.sh` answers with `t3 workflow signal` when `GATE_AUTO=1`.
- **Publisher:** a `step` that writes the file. No model involved.

`out/roas.md` was produced. Answering `hold` in another run stopped it and left the file untouched. For `CTR`, which already exists, the checker rejected the first draft and nothing was published. The second draft then timed out on a stalled endpoint, so the run ended paused and the "rejected twice" stop was not reached.

## Numbers

| Measure | Value |
|---|---|
| Install time | about 14 s, OpenCode included |
| Pipeline wall time | 32.9 s, gate excluded (34.9 s with it) |
| Model calls / tokens | 7 calls, 210,095 in / 4,894 out |
| Glue lines | 39 TypeScript + 11 shell + 22 JSON config |
| Resume after kill | yes, automatic |
| Human gate | built in |

## What a team should know

1. **Recovery is the best part.** I sent SIGKILL to the server during the checker and again at the gate. After each restart the run continued without a command. The writer was not rerun, and the question was still open.
2. **A crash can duplicate agent work.** After the kill during the checker, model calls overlapped and four calls submitted the checker's result. The log had warned that the OpenCode process "will keep running if this server crashes". The sandbox blocks process inspection, which probably caused that warning, so a normal machine may clean up (not verified). Keep side effects in idempotent steps.
3. **Prompts are heavy.** Each agent call carried 96 tool definitions and about 40,000 prompt tokens, even for "say hello". A 100-word page cost 210,000 input tokens. A plain script making two direct calls would be far cheaper.
4. **Timeouts pause, they do not fail.** The local endpoint stalled (395 s and 723 s on single calls), so my 5-minute step limit stopped the agent and paused the run. This happened three times. An agent that timed out waits for a person: `t3 workflow resume` reran only that step, and it passed the one time I tried it. Unattended pipelines need an alert on `paused`, or `agent.try`. Two of the stops were recorded about 7 and 12 minutes after the step began, later than the limit; cause not verified.
5. **Kill the right process.** With the npm launcher, `kill -9` hit only the wrapper. The server kept running, and restarts failed with `ServerAlreadyRunningError`. Send SIGTERM, or supervise the runtime binary directly.
