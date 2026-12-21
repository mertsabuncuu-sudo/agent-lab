#!/bin/sh
# Usage: pipeline/run.sh TERM [extra opencode run flags]. Run from the folder that holds fixtures/ and out/.
# Unattended mode passes --auto, which approves the publisher's "ask" permission (the human gate).
term="$1"; shift
cd "$(dirname "$0")/.." && mkdir -p out
OPENCODE_CONFIG="$PWD/pipeline/opencode.json" exec opencode run --agent glossary "$@" "Term: $term" </dev/null
