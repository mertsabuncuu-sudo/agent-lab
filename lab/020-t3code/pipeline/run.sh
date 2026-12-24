#!/bin/sh
# Usage: run.sh TERM KEY. Needs `t3 serve` running. GATE_AUTO=1 answers the gate; otherwise it waits for a person.
run=$(t3 workflow start glossary --input "{\"term\":\"$1\"}" --key "$2" --json | grep -o '"runId":"[^"]*' | cut -d'"' -f4)
until t3 workflow show "$run" --json | grep -qE '"status":"(paused|stopped|cancelled)"|"status":"completed","detail":[^,]*,"result":"out/'; do
  if [ -n "$GATE_AUTO" ] && t3 workflow show "$run" --json | grep -q '"name":"publish"'; then
    t3 workflow questions
    t3 workflow signal '{"choice":"publish"}' --run "$run" --wait publish
  fi
  sleep 1
done
t3 workflow show "$run" --json
