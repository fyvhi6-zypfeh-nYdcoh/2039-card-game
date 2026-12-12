# -*- coding: utf-8 -*-
"""L8 金卡预览页生成器：扫描 client/public/assets/cards/*/l8_*.png → _cardart_pilot/l8_preview.html"""
import glob, json, os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = os.path.join(BASE, "client", "public", "assets", "cards")
MANIFEST = os.path.join(BASE, "scripts", "kards_manifest.json")
OUT = os.path.join(BASE, "_cardart_pilot", "l8_preview.html")

m = json.load(open(MANIFEST, encoding="utf-8"))
country_cn = {x["cdir"]: x["country_name"] for x in m}
cats = {"infantry": "步兵", "light_tank": "轻坦克", "medium_tank": "中坦克", "heavy_tank": "重坦克",
        "missile": "导弹", "submarine": "潜艇", "carrier": "航母", "battleship": "战列舰",
        "aa_gun": "防空", "at_gun": "反坦克炮", "fighter": "战机", "bomber": "轰炸机"}

cards = sorted(glob.glob(os.path.join(CARDS, "*", "l8_*.png")))
rows = {}
for p in cards:
    rel = os.path.relpath(p, os.path.dirname(OUT)).replace(os.sep, "/")
    cdir = os.path.basename(os.path.dirname(p))
    rows.setdefault(cdir, []).append(rel)
done = sum(len(v) for v in rows.values())
total = len(m)

html = ['''<!DOCTYPE html><html lang="zh"><head><meta charset="utf-8">
<title>2039 L8 金卡预览</title><style>
body{background:#1a1814;color:#e8dcc0;font-family:"Microsoft YaHei",sans-serif;padding:28px;}
h1{font-size:22px;color:#d9a341;letter-spacing:2px;}
.meta{color:#9a8b6a;font-size:13px;margin-bottom:8px;}
.bar{height:8px;background:#2c2820;border-radius:4px;margin:10px 0 6px;max-width:520px;}
.bar>i{display:block;height:100%;background:linear-gradient(90deg,#8a6a20,#d9a341);border-radius:4px;}
h2{font-size:16px;color:#c8b78a;border-left:4px solid #d9a341;padding-left:10px;margin:30px 0 12px;}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:16px;}
.card{position:relative;border-radius:6px;overflow:hidden;box-shadow:0 4px 14px rgba(0,0,0,.55);transition:transform .15s;}
.card:hover{transform:translateY(-4px) scale(1.03);}
.card img{width:100%;display:block;}
.card .tag{position:absolute;left:0;right:0;bottom:0;background:linear-gradient(transparent,rgba(0,0,0,.85));padding:16px 8px 6px;font-size:12px;color:#f0e2bd;text-align:center;letter-spacing:1px;}
</style></head><body>''',
f'<h1>2039 · L8 老兵金卡（KARDS 现代战争风）</h1>',
f'<div class="meta">进度 {done} / {total}　|　规格 320×480　|　金色边框 + 四角焦痕 + 火花迸溅 + 战损刮痕</div>',
f'<div class="bar"><i style="width:{done * 100 // total}%"></i></div>',
f'<div class="meta">{done * 100 // total}% · 已完成国家：{"、".join(country_cn[c] for c in rows)}</div>']
for cdir, items in rows.items():
    html.append(f'<h2>{country_cn.get(cdir, cdir)}</h2><div class="grid">')
    for rel in sorted(items):
        cat = os.path.basename(rel).split("_")[1]
        html.append(f'<div class="card"><img src="{rel}" loading="lazy">'
                    f'<div class="tag">{cats.get(cat, cat)}</div></div>')
    html.append('</div>')
html.append('</body></html>')

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write("\n".join(html))
print(f"OK {done}/{total} -> {OUT}")
