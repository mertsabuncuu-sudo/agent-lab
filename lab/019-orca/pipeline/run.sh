#!/usr/bin/env bash
# NOT EXECUTED: the Orca runtime never started in this sandbox (see RUN.md).
# This is the planned mapping of the glossary pipeline onto Orca orchestration
# (Run + Tasks + workers + decision gate), written from docs/site/content/docs/cli/orchestration.mdx.
# Worker agent: opencode, configured separately to use the local OpenAI-compatible endpoint.
set -euo pipefail
O="orca orchestration"
RUN=$($O run-create --objective "Glossary page for ROAS" --json | jq -r .result.runId)
W=$($O task-create --task-title Writer --spec "Write out/draft.md: glossary page for ROAS, definition <60 words, one worked example with numbers, three related terms." --json | jq -r .result.taskId)
C=$($O task-create --task-title Checker --spec "Compare out/draft.md with fixtures/existing.md; report worker_done with body REJECT if it repeats it, else PASS." --json | jq -r .result.taskId)
P=$($O task-create --task-title Publisher --spec "Copy out/draft.md to out/roas.md." --json | jq -r .result.taskId)
$O worker-start --task "$W" --worktree current --agent opencode
$O check --run "$RUN" --wait                      # worker_done from Writer
$O worker-start --task "$C" --worktree current --agent opencode
$O check --run "$RUN" --wait                      # worker_done from Checker (PASS/REJECT)
# Human gate: built-in decision gate blocks the Publisher task until resolved.
G=$($O gate-create --task "$P" --question "Publish out/draft.md as out/roas.md?" --options '["yes","no"]' --json | jq -r .result.gateId)
$O gate-resolve --id "$G" --resolution yes       # unattended run: auto-approve
$O worker-start --task "$P" --worktree current --agent opencode
$O check --run "$RUN" --wait
