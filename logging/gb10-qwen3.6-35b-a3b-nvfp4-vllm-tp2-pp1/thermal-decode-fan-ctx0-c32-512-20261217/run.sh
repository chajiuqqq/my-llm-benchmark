#!/bin/bash
cd "$(dirname "$0")" || exit 1
begin=$(date +%s)
bash ./bench-thermal-decode.sh >orchestrator.log 2>&1
status=$?
if [[ -s finished ]]; then
 python3 fetch-netdata.py "$((begin-900))" "$(date +%s)" >netdata-fetch.log 2>&1
fi
exit "$status"
