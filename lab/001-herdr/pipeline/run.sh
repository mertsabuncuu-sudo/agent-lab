#!/usr/bin/env bash
# Glossary pipeline orchestrated through herdr's pane primitives.
# Needs a running server: `herdr --session glossary server &`
set -euo pipefail
TERM_NAME=${1:-ROAS}; ROOT=$(cd "$(dirname "$0")/.." && pwd); WORK="$ROOT/work/$TERM_NAME"
H="herdr --session glossary"
PANE=$($H workspace create --cwd "$ROOT" --label "glossary-$TERM_NAME" --no-focus | jq -r '.result.root_pane.pane_id')

step() {  # run one step in the pane and block until it reports a result
  $H pane run "$PANE" "python3 pipeline/steps.py $1 $TERM_NAME $WORK"
  line=$($H pane wait-output "$PANE" --regex "STEP $1 OK|REJECTED|Error" --timeout 180000 | jq -r '.result.matched_line')
  echo "$line"; [[ $line == "STEP $1 OK" ]]
}

start=$(date +%s)
step write
step check
# Human gate: the gate step blocks on input() in the pane. A person can attach
# (`herdr session attach glossary`) and type y; unattended runs auto-approve here.
$H pane run "$PANE" "python3 pipeline/steps.py gate $TERM_NAME $WORK"
$H pane wait-output "$PANE" --match "APPROVE? [y/N]" >/dev/null
gate_start=$(date +%s)
[[ ${HERDR_GATE_AUTO:-1} == 1 ]] && $H pane send-text "$PANE" "y" && $H pane send-keys "$PANE" enter
$H pane wait-output "$PANE" --regex "STEP gate OK|GATE REJECTED" | jq -r '.result.matched_line'
gate_secs=$(( $(date +%s) - gate_start ))
step publish
echo "wall_secs_excl_gate=$(( $(date +%s) - start - gate_secs ))"
