#!/usr/bin/env bash
# 重新生成 onesheet 接手指南：onesheet-data.json -> onesheet.html -> onesheet.png
# 模板来自 html-text2png skill，脚本只给它补一个 tree 模块（目录树）。
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
skill_dir="/home/dev/.config/magpie/library/skills/html-text2png"
data="$script_dir/onesheet-data.json"
template="$script_dir/onesheet-template.html"
html="$script_dir/onesheet.html"
png="$script_dir/onesheet.png"

python3 - "$skill_dir/assets/text-card.html" "$template" <<'PY'
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_text(encoding="utf-8")
css_anchor = "    /* list */"
js_anchor = '      } else if (section.type === "list") {'
if css_anchor not in source or js_anchor not in source:
    raise SystemExit("skill 模板结构变了，找不到插入锚点")

tree_css = """    /* tree */
    .tree-group + .tree-group { margin-top: 20px; }
    .tree-title { font-size: 17px; font-weight: 700; color: var(--muted); margin: 16px 0 6px; }
    .tree-row { display: grid; grid-template-columns: 44px 336px 1fr; align-items: baseline; column-gap: 10px; padding: 7px 0; }
    .tree-row .tk { font: 600 18px/1.4 "DejaVu Sans Mono", "Noto Sans Mono", ui-monospace, monospace; color: var(--muted); white-space: pre; }
    .tree-row .tn { font: 700 18px/1.4 "DejaVu Sans Mono", "Noto Sans Mono", ui-monospace, monospace; color: var(--ink); white-space: nowrap; }
    .tree-row .td { font-size: 17px; line-height: 1.45; color: color-mix(in srgb, var(--ink) 78%, var(--muted)); }
    .tree-row.root .tn { color: var(--accent); }

"""
tree_js = """      } else if (section.type === "tree") {
        const groups = (section.groups || []).map(group => {
          const title = group.title ? `<div class="tree-title">${escaped(group.title)}</div>` : "";
          const rows = (group.rows || []).map(row => {
            const raw = String(row.glyph || "");
            const lead = (raw.match(/^ */) || [""])[0].length;
            const pad = lead ? ` style="padding-left:${lead * 9}px"` : "";
            return `<div class="tree-row${row.root ? " root" : ""}"><span class="tk">${escaped(raw.trim())}</span><span class="tn"${pad}>${escaped(row.name)}</span><span class="td">${escaped(row.note || "")}</span></div>`;
          }).join("");
          return `<div class="tree-group">${title}${rows}</div>`;
        }).join("");
        body = `<div class="tree">${groups}</div>`;
"""

source = source.replace(css_anchor, tree_css + css_anchor, 1)
source = source.replace(js_anchor, tree_js + js_anchor, 1)
Path(sys.argv[2]).write_text(source, encoding="utf-8")
PY

python3 "$skill_dir/scripts/build.py" "$template" "$data" "$html"
python3 "$skill_dir/scripts/export_png.py" "$html" "$png" \
  --width 1152 --scale 2 --selector '#poster' --mobile-check
