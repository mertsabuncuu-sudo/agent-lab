#!/usr/bin/env bash
# Glossary pipeline on DeepCode: Writer+Checker = one durable Goal with a confirmed check,
# Gate = DeepCode's durable approval on the Publisher's write, Publisher = an Ask-mode Turn.
set -euo pipefail
cd "$(dirname "$0")/.."
M=(--connection local --model gpt-4o-mini)
rm -rf drafts out

# 1+2. Writer, checked by pipeline/check.py before DeepCode accepts "done".
deepcode loop "Write the file drafts/roas.md: a Markdown glossary page for the marketing term ROAS \
(return on ad spend). Same layout as fixtures/existing.md: a '# ROAS (return on ad spend)' title, a \
'**Definition:**' line under 60 words, a '**Worked example:**' line with concrete numbers, and a \
'**Related terms:**' line with exactly three comma-separated terms. Do not copy wording from \
fixtures/existing.md. Do not create or change anything under out/. Then run the check command." \
  -w . --trust "${M[@]}" --access full-access --token-budget 200000 \
  --check 'python3 pipeline/check.py drafts/roas.md fixtures/existing.md'

# 3+4. Publisher runs in Ask mode; its write waits as a durable approval (the gate).
deepcode exec "Create out/roas.md with exactly the content of drafts/roas.md (read it, then write \
it unchanged with the write tool). Do nothing else." -w . "${M[@]}" --access ask --detach
until apr=$(deepcode approvals list --json | python3 -c 'import json,sys;p=json.load(sys.stdin)["pending"];print(p[0]["id"]) if p else exit(1)'); do sleep 1; done
echo "GATE $(date +%s) pending $apr — draft to publish:"; cat drafts/roas.md
deepcode approvals approve "$apr" >/dev/null   # unattended run: auto-approve
echo "APPROVED $(date +%s)"
until [ -f out/roas.md ]; do sleep 1; done
echo "published out/roas.md"
