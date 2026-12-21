from __future__ import annotations

import base64
import html
import re
from pathlib import Path

import markdown
from weasyprint import HTML


REPORT_DIR = Path(__file__).resolve().parent
SOURCE = REPORT_DIR / "customer-report.md"
OUTPUT = REPORT_DIR / "customer-report.pdf"
LOGO = REPORT_DIR / "assets/soliside-logo-full-color.png"


def image_data_uri(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def split_report(text: str) -> tuple[str, str]:
    lines = text.splitlines()
    title = next((line[2:].strip() for line in lines if line.startswith("# ")), "GB300 推理性能实测报告")
    first_section = next((i for i, line in enumerate(lines) if line.startswith("## 一、")), len(lines))
    preamble = "\n".join(lines[1:first_section]).strip()
    body = "\n".join(lines[first_section:]).strip()
    return title, preamble, body


def extract_metadata(preamble: str) -> tuple[list[str], str]:
    metadata = []
    summary = ""
    for block in re.split(r"\n\s*\n", preamble):
        if block.startswith("**"):
            metadata.extend(re.sub(r"^\*\*(.*?)\*\*$", r"\1", line.strip()) for line in block.splitlines() if line.strip())
        elif block.strip():
            summary = block.strip()
    return metadata, summary


def build_html() -> str:
    source = SOURCE.read_text(encoding="utf-8")
    title, preamble, body = split_report(source)
    metadata, summary = extract_metadata(preamble)
    body_html = markdown.markdown(
        body,
        extensions=["tables", "fenced_code", "sane_lists", "nl2br"],
        output_format="html5",
    )
    metadata_html = "".join(
        f'<div class="meta-item"><span>{html.escape(re.sub(r"^\*\*(.*?)\*\*$", r"\1", item.split("：", 1)[0]))}</span>'
        f'<strong>{html.escape(item.split("：", 1)[1] if "：" in item else item)}</strong></div>'
        for item in metadata
    )
    logo_uri = image_data_uri(LOGO)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>{html.escape(title)}</title>
  <style>
    @page {{
      size: A4;
      margin: 18mm 15mm 17mm 15mm;
      @top-left {{ content: "SOLISIDE  /  PERFORMANCE REPORT"; color: #0f6fad; font: 600 8px/1.2 'Times New Roman', 'Source Han Sans SC', sans-serif; letter-spacing: .8px; }}
      @top-right {{ content: "GB300 · 2026.12"; color: #646f7f; font: 400 8px/1.2 'Times New Roman', 'Source Han Sans SC', sans-serif; }}
      @bottom-left {{ content: "Soliside · Confidential"; color: #8491a1; font: 400 8px/1.2 'Times New Roman', 'Source Han Sans SC', sans-serif; }}
      @bottom-right {{ content: "第 " counter(page) " 页"; color: #8491a1; font: 400 8px/1.2 'Times New Roman', 'Source Han Sans SC', sans-serif; }}
    }}
    @page cover {{ margin: 0; @top-left {{ content: none; }} @top-right {{ content: none; }} @bottom-left {{ content: none; }} @bottom-right {{ content: none; }} }}
    @font-face {{ font-family: 'Source Han Sans SC'; src: url('assets/fonts/SourceHanSansSC-Regular.otf') format('opentype'); font-weight: 400; }}
    @font-face {{ font-family: 'Source Han Sans SC'; src: url('assets/fonts/SourceHanSansSC-Bold.otf') format('opentype'); font-weight: 600 800; }}
    @font-face {{ font-family: 'Times New Roman'; src: url('assets/fonts/NimbusRoman-Regular.otf') format('opentype'); font-weight: 400; }}
    @font-face {{ font-family: 'Times New Roman'; src: url('assets/fonts/NimbusRoman-Bold.otf') format('opentype'); font-weight: 700; }}
    :root {{ color: #1a2533; font-family: 'Source Han Sans SC', sans-serif; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; background: #f4f6f9; color: #1a2533; font-family: 'Times New Roman', 'Nimbus Roman', 'Source Han Sans SC', serif; font-size: 11px; line-height: 1.72; }}
    .cover {{ page: cover; min-height: 297mm; background: linear-gradient(135deg, #0b2540 0%, #0b2540 58%, #0f6fad 100%); color: #fff; padding: 25mm 22mm 20mm; position: relative; overflow: hidden; }}
    .cover::after {{ content: ""; position: absolute; width: 150mm; height: 150mm; right: -70mm; bottom: -78mm; border: 1px solid rgba(121,182,82,.55); border-radius: 50%; box-shadow: 0 0 0 20mm rgba(121,182,82,.06), 0 0 0 40mm rgba(121,182,82,.04); }}
    .cover-logo {{ width: 54mm; height: auto; position: relative; z-index: 1; }}
    .cover-kicker {{ margin-top: 45mm; color: #8cc866; font-size: 11px; font-weight: 600; letter-spacing: 2px; position: relative; z-index: 1; }}
    .cover h1 {{ margin: 9px 0 14px; max-width: 165mm; font-size: 30px; line-height: 1.35; font-weight: 700; letter-spacing: -.5px; position: relative; z-index: 1; }}
    .cover .subtitle {{ max-width: 145mm; color: #c5d3e2; font-size: 13px; line-height: 1.9; position: relative; z-index: 1; }}
    .cover-rule {{ width: 25mm; height: 3px; background: #79b652; margin: 16mm 0 12mm; position: relative; z-index: 1; }}
    .cover-meta {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px 30px; width: 150mm; position: relative; z-index: 1; }}
    .cover-meta .meta-item {{ border-top: 1px solid rgba(197,211,226,.3); padding-top: 8px; }}
    .cover-meta span {{ display: block; color: #91a7bb; font-size: 9px; margin-bottom: 2px; }}
    .cover-meta strong {{ display: block; color: #fff; font-size: 10px; font-weight: 500; }}
    .cover-foot {{ position: absolute; bottom: 9mm; left: 22mm; color: #91a7bb; font-size: 9px; z-index: 1; }}
    .content {{ background: #f4f6f9; }}
    h2 {{ page-break-before: always; margin: 0 -15mm 9mm; padding: 10mm 15mm 5mm; color: #fff; background: #0b2540; font-size: 21px; line-height: 1.35; font-weight: 600; border-bottom: 4px solid #79b652; }}
    h3 {{ margin: 20px 0 8px; padding-left: 10px; border-left: 3px solid #1582c7; color: #0b2540; font-family: 'Source Han Sans SC', sans-serif; font-size: 15px; line-height: 1.5; page-break-after: avoid; }}
    h4 {{ margin: 14px 0 6px; color: #0f6fad; font-size: 11px; line-height: 1.5; page-break-after: avoid; }}
    p {{ margin: 6px 0 9px; }}
    ul {{ margin: 5px 0 12px; padding-left: 18px; }}
    li {{ margin: 2px 0; }}
    strong {{ color: #0b5c91; }}
    code {{ padding: 1px 4px; border-radius: 3px; background: #eef1f4; color: #3f7a23; font-family: 'Noto Sans Mono CJK SC', monospace; font-size: 9px; }}
    table {{ width: 100%; margin: 7px 0 12px; border-collapse: separate; border-spacing: 0; background: #fff; border: 1px solid #dde3ea; border-radius: 7px; overflow: hidden; box-shadow: 0 1px 2px rgba(16,32,51,.06); page-break-inside: auto; font-size: 8.4px; line-height: 1.4; }}
    thead {{ display: table-header-group; }}
    th {{ background: #e8f3fb; color: #0b2540; font-weight: 600; text-align: left; }}
    th, td {{ padding: 4px 6px; border-right: 1px solid #dde3ea; border-bottom: 1px solid #dde3ea; vertical-align: middle; }}
    th:last-child, td:last-child {{ border-right: 0; }}
    tr:last-child td {{ border-bottom: 0; }}
    tbody tr:nth-child(even) {{ background: #f7f9fb; }}
    tbody tr:hover {{ background: #eef6e7; }}
    td:not(:first-child), th:not(:first-child) {{ text-align: center; font-variant-numeric: tabular-nums; }}
    h3 + table th:first-child, h3 + table td:first-child {{ white-space: nowrap; }}
    blockquote {{ margin: 12px 0; padding: 9px 13px; border-left: 3px solid #79b652; background: #eef6e7; color: #3f7a23; }}
    .content > p:first-of-type {{ color: #4a5668; }}
    del {{ color: #8491a1; }}
    .content > h2, .content > h3, .content > h4, .content > ul, .content > table {{ break-inside: avoid; }}
    p {{ orphans: 2; widows: 2; }}
  </style>
</head>
<body>
  <section class="cover">
    <img class="cover-logo" src="{logo_uri}" alt="Soliside">
    <div class="cover-kicker">AI INFERENCE PERFORMANCE BENCHMARK</div>
    <h1>{html.escape(title)}</h1>
    <div class="subtitle">面向客户的 GB300 单机实测数据报告<br>聚焦真实部署下的首字延迟、单路速度与整机吞吐</div>
    <div class="cover-rule"></div>
    <div class="cover-meta">{metadata_html}</div>
    <div class="cover-foot">Soliside · NVIDIA DGX Station · Customer Edition</div>
  </section>
  <main class="content">{body_html}</main>
</body>
</html>"""


if __name__ == "__main__":
    HTML(string=build_html(), base_url=str(REPORT_DIR)).write_pdf(str(OUTPUT))
    print(OUTPUT)
