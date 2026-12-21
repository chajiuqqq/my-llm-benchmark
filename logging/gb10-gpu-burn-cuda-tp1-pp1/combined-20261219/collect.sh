#!/bin/bash
set -eu
cd "$(dirname "$0")"
remote=spark-b4fd:apps/gpu-burn-0d19c94/combined-20261219
for i in $(seq 1 52); do
  if scp -q -o BatchMode=yes -o ConnectTimeout=8 "$remote/deployment.json" state.tmp; then
    if grep -Eq '"status": "(done|aborted)"' state.tmp; then
      mkdir -p incoming
      if scp -q -o BatchMode=yes -o ConnectTimeout=8 "$remote/*.json" "$remote/data.jsonl" "$remote/deployment.md" "$remote/*.log" incoming/ && test -s incoming/summary.json && test ! -e result; then
        mv incoming result
        mv state.tmp final-state.json
        exit 0
      fi
    else
      mv state.tmp live.json
    fi
  fi
  sleep 180
done
exit 1
