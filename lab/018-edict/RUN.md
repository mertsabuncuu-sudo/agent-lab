# cft0808/edict — hands-on

Result: partly works — edict main @ 14a2075 (2026-05-06, no release tags) on OpenClaw 2026.12.14 (npm), Python 3.10.6

## Install

Edict is not a package. It is agent prompts (`SOUL.md`), an installer, a JSON kanban/state machine and a dashboard on top of OpenClaw. With no release tag to pin, I pinned the commit.

```
git clone --bare --depth 1 --template= https://github.com/cft0808/edict edict.git && git --work-tree=edict checkout HEAD -- .
npm install openclaw@2026.12.14     # 50 s
# openclaw.json: "local" openai-completions provider, params.streaming=false
./install.sh                        # 49 s
```

Then about 10 minutes of repair. `install.sh` writes `agents.list`, which OpenClaw 2026.12.14 rejects as invalid config. `openclaw doctor --fix` failed: its own sqlite-maintenance process held the lock. I migrated by hand to `agents.entries` plus `agents.ownership: "explicit"`.

## Hello run

- `openclaw agent --local --agent taizi -m "Reply with exactly: ready"` replied correctly through the local endpoint in 92 s.
- `openclaw gateway run` exited at startup with "state is undergoing offline maintenance". I could not fix this. It may be caused by the sandbox (not verified). Edict's dashboard dispatches agents only through the gateway, so it logged "Gateway 未启动" (gateway not started) and skipped every dispatch.

## Shared task

`pipeline/run.py` runs the Edict dashboard API, then loops on the task's kanban state and runs one embedded OpenClaw turn per department:

- **Create:** `POST /api/create-task` (下旨, issuing the edict) creates task `JJC-…` in state `Taizi`, then moves it to `Zhongshu`.
- **Writer:** the 中书省 agent `zhongshu` drafts the page. State moves to `Menxia`.
- **Checker:** the 门下省 agent `menxia` compares the draft with `fixtures/existing.md`. REJECT becomes `review-action reject` (封驳, veto), which sends the task back to `Zhongshu`.
- **Human gate:** the task waits in `Menxia` until 御批 (imperial approval) by dashboard button or `POST /api/review-action approve`. With `AUTO_APPROVE=1` the driver posts the approval itself.
- **Publisher:** the 礼部 (documents) agent `libu` writes `out/roas.md` with its file tool. Then `done` moves the task to `Review`. The move to `Done` is diverted to `PendingConfirm` by Edict's rule for high-risk transitions, and `confirm` finishes it.

`out/roas.md` was produced in all three runs. The Checker approved every draft, so the veto path was never exercised.

## Numbers

| Measure | Value |
|---|---|
| Install time | ~100 s of commands, plus ~10 min of config repair |
| Pipeline wall time | 122 s on a clean run (gate excluded) |
| Model calls / tokens | 3 agent turns per run. A trivial turn uses ~13.5k input tokens. The runner adds the totals |
| Glue lines | 79 |
| Resume after kill | yes. Killed during the Checker turn; on restart the Writer was skipped |
| Human gate | built in (the 御批 states and API). The wait loop is our code |

## What a team should know

- The installer is out of date: current OpenClaw rejects the `agents.list` config it writes. Pin an OpenClaw version that Edict was tested with. The repo does not name one.
- Each agent turn has a heavy fixed cost: 35–90 s and ~13k prompt tokens even for "reply ready". Plain scripts would be much faster for a 3-step job.
- The real value is the state machine. Veto, human approval and `PendingConfirm` are persisted states with a flow log, so resume needs only "read the state". Our first restart crashed because the killed run's OpenClaw child was still running.
- Without the gateway, Edict marks dispatches "gateway-offline" and nothing moves. An external driver had to push the states.
- The role prompts tell agents to run the whole bureaucracy themselves. I had to say "do not call any tools" in every message to keep the steps separate.
