#!/usr/bin/env bash
set -euo pipefail
python3 - <<'PY'
import json
import os
import urllib.request

port = os.environ.get("PORT", "8000")
with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/models", timeout=4) as response:
    data = json.load(response)
if not data.get("data"):
    raise SystemExit("no models returned")
PY
