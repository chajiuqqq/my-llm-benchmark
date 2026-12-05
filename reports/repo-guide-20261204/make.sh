#!/usr/bin/env bash
# 重新生成接手指南卡片：data.json -> repo-guide.html -> repo-guide.png
# 用法：bash reports/repo-guide-20261204/make.sh [minimal|technical]
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skill_dir="/home/dev/.config/magpie/library/skills/html-text2png"
theme="${1:-minimal}"
data="$script_dir/data.json"
html="$script_dir/repo-guide.html"
png="$script_dir/repo-guide.png"

if [ "$theme" != "minimal" ]; then
  data="$script_dir/data-$theme.json"
  html="$script_dir/repo-guide-$theme.html"
  png="$script_dir/repo-guide-$theme.png"
fi

python3 "$skill_dir/scripts/build.py" "$skill_dir/assets/text-card.html" "$data" "$html"

# 模板表格列之间没有横向留白，这里只补列间距，不改数据与字号
python3 - "$html" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
patch = """<style>
    table.grid th + th, table.grid td + td, table.grid tbody th + td { padding-left: 20px; }
    table.grid thead th + th .ph { display: block; }
  </style>
</head>"""
if "table.grid th + th" not in source:
    source = source.replace("</head>", patch, 1)
    path.write_text(source, encoding="utf-8")
PY

python3 "$skill_dir/scripts/export_png.py" "$html" "$png" \
  --width 1152 --scale 2 --selector '#poster' --mobile-check
