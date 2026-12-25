# agent-lab

A lab notebook on AI agent orchestration. One tool a day, run for real: installed in a sandbox, pointed at a model, and made to build the same small production pipeline, with the numbers written down.

I run about ten scheduled marketing pipelines in production (content, reporting, an inbox assistant). This notebook is where I compare the tools that could replace my own glue code, with the same questions asked of each.

## How an entry is made

1. **Hands-on run** ([`tasks/hands-on.md`](tasks/hands-on.md)): an agent installs the tool in a sandbox (it writes only to its own folder, sees no secrets, and reaches only package registries), runs the tool's hello example, then builds the shared pipeline from [`harness/TASK.md`](harness/TASK.md): writer, checker, human gate, publisher. It records install time, wall time, glue code, resume after a kill, and whether the human gate is built in.
2. **One model behind every tool**: a cheap model sits behind an OpenAI-compatible bridge ([`harness/shim.py`](harness/shim.py)), so each tool runs against the same model and every call is counted.
3. **Field notes** (`NOTE.md`) summarise the architecture from the code, and a CI job checks that the tool installs on a clean runner.

The agent writes `RUN.md`. Call counts and token totals come from the bridge log, not from the agent.

## Entries (18)

| # | Repository | Language | Clean install (CI) | Hands-on | Verdict |
|---|---|---|---|---|---|
| [021](lab/021-oh-my-claudecode/RUN.md) | [Yeachan-Heo/oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode) |  | pending | [partly works — oh-my-claude-sisyphus 5.29.0 (npm, latest), Claude Code 2.1.358 as host, Node 24, macOS arm64. The `omc graph` runtime ran the whole shared task. `omc setup` and the in-session modes (`/autopilot`, `/team`) were not tested.](lab/021-oh-my-claudecode/RUN.md) |  |
| [020](lab/020-t3code/RUN.md) | [pingdotgg/t3code](https://github.com/pingdotgg/t3code) |  | pending | [works — t3 0.1.17 (npm, latest; self-contained runtime from the GitHub release), driving opencode-ai 1.19.6, macOS arm64](lab/020-t3code/RUN.md) |  |
| [019](lab/019-orca/RUN.md) | [stablyai/orca](https://github.com/stablyai/orca) |  | pending | [does not work (in this sandbox) — Orca 1.4.320 (GitHub release `Orca-1.4.320-arm64-mac.zip`, latest per `latest-mac.yml`, released 2026-12-23), macOS arm64](lab/019-orca/RUN.md) |  |
| [018](lab/018-edict/RUN.md) | [cft0808/edict](https://github.com/cft0808/edict) |  | pending | [partly works — edict main @ 14a2075 (2026-05-06, no release tags) on OpenClaw 2026.12.14 (npm), Python 3.10.6](lab/018-edict/RUN.md) |  |
| [017](lab/017-deepcode/RUN.md) | [HKUDS/DeepCode](https://github.com/HKUDS/DeepCode) |  | pending | [partly works — deepcode-hku 2.5.0 (PyPI, latest tag v2.5.0), Python 3.12.16 via uv](lab/017-deepcode/RUN.md) |  |
| [016](lab/016-openviking/RUN.md) | [volcengine/OpenViking](https://github.com/volcengine/OpenViking) |  | pending | [partly works — openviking 0.5.9 (PyPI, latest tag v0.5.9; openviking_sdk 0.1.24), Python 3.10.6, local server mode](lab/016-openviking/RUN.md) |  |
| [015](lab/015-plano/RUN.md) | [katanemo/plano](https://github.com/katanemo/plano) |  | pending | [does not work (in this sandbox) — planoai 0.4.40 (PyPI, latest tag 0.4.40; Envoy v1.37.8, brightstaff + WASM 0.4.40), Python 3.10.6, native mode](lab/015-plano/RUN.md) |  |
| [014](lab/014-agentuniverse/RUN.md) | [agentuniverse-ai/agentUniverse](https://github.com/agentuniverse-ai/agentUniverse) |  | pending | [works — agentUniverse 0.0.19.1 (PyPI, examples from tag v0.0.19.1), Python 3.10.6](lab/014-agentuniverse/RUN.md) |  |
| [012](lab/012-ax/RUN.md) | [google/ax](https://github.com/google/ax) |  | pending | [does not work (in this sandbox) — ax CLI v0.4.0 (API v1alpha1), latest release tag v0.4.0](lab/012-ax/RUN.md) |  |
| [011](lab/011-agent-memory/RUN.md) | [tigerless-labs/agent-memory](https://github.com/tigerless-labs/agent-memory) |  | pending | [partly works — agent-memory 0.1.0 (no PyPI release or tag; commit 2648ba0, 2026-11-12), Python 3.15.2 via uv](lab/011-agent-memory/RUN.md) |  |
| [010](lab/010-hindsight/RUN.md) | [hindsightai/hindsight](https://github.com/hindsightai/hindsight) |  | pending | [does not work (in this sandbox) — hindsight-all 1.3.1 (hindsight-api-slim 1.3.1, hindsight-client 1.3.1, pg0-embedded 0.18.1), Python 3.12.16](lab/010-hindsight/RUN.md) |  |
| [008](lab/008-metagpt/RUN.md) | [FoundationAgents/MetaGPT](https://github.com/FoundationAgents/MetaGPT) |  | pending | [partly works — metagpt 0.8.2 (PyPI, latest tag v0.8.2), Python 3.10.6](lab/008-metagpt/RUN.md) |  |
| [007](lab/007-swarms/RUN.md) | [kyegomez/swarms](https://github.com/kyegomez/swarms) |  | pending | [works — swarms 18.0.0 (PyPI; pulls litellm 1.76.1, openai 3.65.0), Python 3.10.6](lab/007-swarms/RUN.md) |  |
| [005](lab/005-agency-swarm/RUN.md) | [VRSEN/agency-swarm](https://github.com/VRSEN/agency-swarm) |  | pending | [works — agency-swarm 1.11.0 (pulls openai-agents 0.18.1), Python 3.12.16](lab/005-agency-swarm/RUN.md) |  |
| [004](lab/004-camel/RUN.md) | [camel-ai/camel](https://github.com/camel-ai/camel) |  | pending | [partly works (camel-ai 0.2.90, Python 3.10)](lab/004-camel/RUN.md) |  |
| [003](lab/003-swarm/RUN.md) | [openai/swarm](https://github.com/openai/swarm) |  | pending | [works](lab/003-swarm/RUN.md) |  |
| [002](lab/002-opencode/RUN.md) | [anomalyco/opencode](https://github.com/anomalyco/opencode) | TypeScript | installs in 9s | [works — opencode-ai 1.19.6 (npm, latest; Bun-built binary), macOS arm64](lab/002-opencode/RUN.md) | OpenCode is a terminal coding agent with a built-in subagent tool, suited to hands-on code work rather than a general agent workflow platform. |
| [001](lab/001-herdr/RUN.md) | [herdrdev/herdr](https://github.com/herdrdev/herdr) | Rust | installs in 1s | [does not work (in this sandbox) — herdr 0.9.5 (GitHub release binary, latest per `distribution/latest.json`), macOS arm64](lab/001-herdr/RUN.md) | herdr is a terminal runtime, not an agent framework; it keeps agent panes alive and shows which are working, blocked, or idle. |

## Layout

```
lab/NNN-name/   RUN.md, run.json, pipeline/, out/ (hands-on); NOTE.md, try.sh, result.json (notes, CI)
tasks/          the briefs the models work from
harness/        the shared benchmark task and, later, our own harness
weekly/         weekly comparisons
```

MIT licensed. Notes quote small snippets from the repositories they describe; those remain under their own licenses.
