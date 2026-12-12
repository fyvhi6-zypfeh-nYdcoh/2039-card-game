# -*- coding: utf-8 -*-
"""把 2039 v2 卡牌分类总表渲染为可浏览的 HTML（风格对齐主站深色终端风）"""

import html
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from game.core import cardclass as CC          # noqa: E402


def md_to_html(md: str) -> str:
    out, lines = [], md.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("|") and i + 1 < len(lines) and set(lines[i + 1].replace("|", "").strip()) <= set("-: "):
            # 表格
            head = [c.strip() for c in ln.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append("<table><thead><tr>")
            for h in head:
                out.append(f"<th>{html.escape(h)}</th>")
            out.append("</tr></thead><tbody>")
            for r in rows:
                out.append("<tr>")
                for c in r:
                    cls = "hot" if "★" in c else ""
                    out.append(f'<td class="{cls}">{html.escape(c) or "&nbsp;"}</td>')
                out.append("</tr>")
            out.append("</tbody></table>")
            continue
        if ln.startswith("# "):
            out.append(f"<h1>{html.escape(ln[2:])}</h1>")
        elif ln.startswith("## "):
            out.append(f"<h2>{html.escape(ln[3:])}</h2>")
        elif ln.startswith("> "):
            out.append(f'<p class="note">{html.escape(ln[2:])}</p>')
        elif ln.startswith("- "):
            out.append(f"<li>{html.escape(ln[2:])}</li>")
        elif ln.strip():
            out.append(f"<p>{html.escape(ln)}</p>")
        i += 1
    return "\n".join(out)


CSS = """
:root{--bg:#0a0e17;--panel:#111827;--panel2:#1a2332;--line:#243044;--txt:#e6edf3;
--muted:#8b9bb4;--blue:#3b82f6;--gold:#f0b429;--red:#e5484d;--green:#30a46c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);
font-family:"JetBrains Mono","Cascadia Code",Consolas,"Microsoft YaHei",monospace;font-size:13px}
.wrap{max-width:1400px;margin:0 auto;padding:28px 22px 60px}
h1{font-size:22px;margin:0 0 6px;letter-spacing:2px}
h1::before{content:"▚ ";color:var(--blue)}
h2{font-size:15px;margin:30px 0 10px;color:var(--blue);border-left:3px solid var(--blue);
padding-left:9px;letter-spacing:1px}
p{margin:4px 0;color:var(--muted);line-height:1.7}
p.note{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--gold);
padding:8px 12px;color:var(--muted);border-radius:4px}
li{margin:2px 0 2px 18px;color:var(--txt);line-height:1.7}
table{width:100%;border-collapse:collapse;margin:10px 0 6px;background:var(--panel);
border:1px solid var(--line);border-radius:6px;overflow:hidden}
th{background:var(--panel2);color:var(--blue);text-align:left;padding:8px 10px;
font-weight:600;font-size:12px;white-space:nowrap;border-bottom:1px solid var(--line)}
td{padding:7px 10px;border-bottom:1px solid rgba(36,48,68,.6);vertical-align:top;line-height:1.6}
tr:last-child td{border-bottom:none}
tbody tr:hover{background:rgba(59,130,246,.07)}
td.hot{color:var(--gold);font-weight:600}
.foot{margin-top:34px;color:var(--muted);font-size:12px;border-top:1px solid var(--line);padding-top:12px}
"""


def main():
    md = CC.build_report()
    body = md_to_html(md)
    out = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2039 v2 卡牌分类总表</title><style>{CSS}</style></head>
<body><div class="wrap">{body}
<div class="foot">2039 v2 · 卡牌分类总表 · 由 game/core/cardclass.py 生成 · 修改数值请直接改该表后重新生成卡池</div>
</div></body></html>"""
    for p in (os.path.join(ROOT, "2039_卡牌分类总表_20261024.html"),
              os.path.join(ROOT, "v2_web", "cardclass.html")):
        with open(p, "w", encoding="utf-8") as f:
            f.write(out)
        print("写入", p)
    with open(os.path.join(ROOT, "2039_卡牌分类总表_20261024.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print("写入 2039_卡牌分类总表_20261024.md")


if __name__ == "__main__":
    main()
