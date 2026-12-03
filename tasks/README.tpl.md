# agent-lab

A lab notebook on AI agent orchestration. One tool a day, run for real: installed in a sandbox, pointed at a model, and made to build the same small production pipeline, with the numbers written down.

I run about ten scheduled marketing pipelines in production (content, reporting, an inbox assistant). This notebook is where I compare the tools that could replace my own glue code, with the same questions asked of each.

## How an entry is made

1. **Hands-on run** ([`tasks/hands-on.md`](tasks/hands-on.md)): an agent installs the tool in a sandbox (it writes only to its own folder, sees no secrets, and reaches only package registries), runs the tool's hello example, then builds the shared pipeline from [`harness/TASK.md`](harness/TASK.md): writer, checker, human gate, publisher. It records install time, wall time, glue code, resume after a kill, and whether the human gate is built in.
2. **One model behind every tool**: a cheap model sits behind an OpenAI-compatible bridge ([`harness/shim.py`](harness/shim.py)), so each tool runs against the same model and every call is counted.
3. **Field notes** (`NOTE.md`) summarise the architecture from the code, and a CI job checks that the tool installs on a clean runner.

The agent writes `RUN.md`. Call counts and token totals come from the bridge log, not from the agent.

## Entries ({{COUNT}})

| # | Repository | Language | Clean install (CI) | Hands-on | Verdict |
|---|---|---|---|---|---|
{{ROWS}}

## Layout

```
lab/NNN-name/   RUN.md, run.json, pipeline/, out/ (hands-on); NOTE.md, try.sh, result.json (notes, CI)
tasks/          the briefs the models work from
harness/        the shared benchmark task and, later, our own harness
weekly/         weekly comparisons
```

MIT licensed. Notes quote small snippets from the repositories they describe; those remain under their own licenses.
