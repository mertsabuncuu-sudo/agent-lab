#!/bin/sh
# Usage: run.sh [approved|denied]. Run from a folder with fixtures/, check.mjs and glossary.graph.json.
mkdir -p work; [ -f work/feedback.md ] || echo none > work/feedback.md
export OMC_GRAPH_OUTPUT_ROUTE=on
omc graph run glossary.graph.json --approval-mode remote --approval-timeout 300 & run=$!
# Unattended stand-in for the person: show the draft, then decide through the tool's own CLI.
while kill -0 $run 2>/dev/null; do
  id=$(omc graph approvals list | grep -o 'gate-act[0-9]*' | head -1)
  [ -n "$id" ] && { cat work/draft.md; omc graph approvals decide glossary-roas "$id" "${1:-approved}" --by auto; break; }
  sleep 0.5
done
wait $run
