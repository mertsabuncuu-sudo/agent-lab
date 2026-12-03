# Weekly task: comparison and one hands-on run

Model tier: medium. Run once a week, supervised.

## Part 1: comparison table (read only)

Read the last seven `lab/*/NOTE.md` and `lab/*/result.json` files. Write `weekly/<YYYY>-W<NN>.md`, at most 400 words:

- One table: tool, unit of work, who routes, where memory lives, human step, installs without account (from `result.json`).
- Three observations that hold across at least two tools. Each cites the entries it comes from.
- One open question to test next week.

Use only what the notes and results say. No new claims about tools.

## Part 2: one hands-on run (needs a person to approve the commands)

Pick the tool from this week whose smoke test passed and whose setup is shortest.
Run the shared benchmark task in `harness/TASK.md` with it. Record in `runs/<date>-<tool>.md`:
commands run, wall time, model calls, tokens, whether the output passed the task's check, and what broke.

Stop and ask before any command that installs system packages, opens a port, or needs a paid key.
