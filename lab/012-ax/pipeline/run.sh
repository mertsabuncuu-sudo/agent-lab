#!/bin/sh
# Driver for the glossary pipeline on AX. NOT EXECUTED (no cluster available).
# Each step is a Task; AX has no DAG/flow object, so ordering lives here.
set -eu
ax apply -f glossary.yaml                # all tasks start Suspended
ax resume task roas-writer               # step 1
ax resume task roas-checker              # step 2 (no cross-task "wait for completion" primitive found in docs)
ax ssh roas-checker -- cat /workspace/draft.md   # needs spec.debug: true
# Human gate: custom code. Tasks start Suspended, so the publisher simply is not resumed until approval.
if [ "${AUTO_APPROVE:-0}" != 1 ]; then printf 'Publish? [y/N] '; read a; [ "$a" = y ] || exit 1; fi
ax resume task roas-publisher            # step 4: writes /workspace/out/roas.md
ax ssh roas-publisher -- cat /workspace/out/roas.md > ../out/roas.md
