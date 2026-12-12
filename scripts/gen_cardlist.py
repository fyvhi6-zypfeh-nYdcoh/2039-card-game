# -*- coding: utf-8 -*-
"""
导出 2039 v2 的完整卡牌列表
==========================================
产物：
  1. 2039_完整卡牌列表_<日期>.md   —— Markdown 全表（按国家分组）
  2. v2_web/cards.html             —— 可在浏览器筛选/搜索的网页版（服务端 /cards.html）
  3. data/cards_v2.csv             —— CSV，便于 Excel / 表格工具处理

用法： python scripts/gen_cardlist.py
"""

import csv
import html
import json
import os
import sys
from collections import Counter, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from game.core import rules as R          # noqa: E402
from game.core import countries as C      # noqa: E402
from game.core import deck as D           # noqa: E402
from game.core import effects as EF       # noqa: E402

DATE = "20261024"
RARITY_RANK = {"elite": 0, "special": 1, "limited": 2, "standard": 3}


def kw_text(c) -> str:
    parts = []
    for k in c.get("keywords", []) or []:
        p = (c.get("params") or {}).get(k)
        parts.append(R.KW_NAME.get(k, k) + (f" {p}" if p else ""))
    return "、".join(parts)


def eff_text(c) -> str:
    effs = c.get("effects") or []
    if not effs:
        return ""
    try:
        return EF.describe_effects(effs)
    except Exception:
        return "；".join(str(s.get("trigger")) for s in effs)


def kind_name(c) -> str:
    if c["kind"] == R.KIND_UNIT:
        return c.get("unit_type_name") or "单位"
    return R.KIND_NAME.get(c["kind"], c["kind"])


def body_text(c) -> str:
    """卡面正文：关键词 + 效果脚本描述（不含单位类型说明）"""
    if c.get("vanilla"):
        return "白板（无关键词 · 无效果，纯身材）"
    bits = []
    kws = kw_text(c)
    if kws:
        bits.append("关键词：" + kws)
    e = eff_text(c)
    if e:
        bits.append(e)
    if c["kind"] == R.KIND_ORDER or c["kind"] == R.KIND_COUNTER:
        bits.append(c.get("text", ""))
    return " ".join(bits).strip()


def sorted_cards(pool):
    cards = [c for c in pool.values() if c["kind"] != R.KIND_HQ]
    cards.sort(key=lambda c: (c["country"], c["weight"],
                              RARITY_RANK[c["rarity"]], c["cost"], c["name"]))
    return cards


# ================================================================== Markdown
def build_markdown(pool, hqs):
    L = []

    def A(s=""):
        L.append(s)

    total = len([c for c in pool.values() if c["kind"] != R.KIND_HQ])
    cnt_kind = Counter(c["kind"] for c in pool.values() if c["kind"] != R.KIND_HQ)
    cnt_rar = Counter(c["rarity"] for c in pool.values() if c["kind"] != R.KIND_HQ)

    A("# 2039 v2 完整卡牌列表\n")
    A(f"> 生成自 `data/cards_v2.json`，共 **{total}** 张战斗卡"
      f"（另 {len(hqs)} 张主国总部）。\n")
    A("## 总览\n")
    A("| 项目 | 数值 |")
    A("|---|---|")
    A(f"| 战斗卡总数 | {total} |")
    A(f"| 单位 / 指令 / 反制 | {cnt_kind.get(R.KIND_UNIT, 0)} / "
      f"{cnt_kind.get(R.KIND_ORDER, 0)} / {cnt_kind.get(R.KIND_COUNTER, 0)} |")
    A("| 精英 / 特殊 / 优秀 / 普通 | "
      + " / ".join(f"{R.rarity_name(r)} {cnt_rar.get(r, 0)}" for r in R.RARITY_ORDER) + " |")
    n_van = len([c for c in pool.values() if c.get("vanilla")])
    A(f"| 白板单位（无关键词无效果） | {n_van} |")
    for t in (R.TIER_MAIN, R.TIER_ALLY):
        ns = C.nations_of(t)
        A(f"| {R.TIER_NAME[t]} | {len(ns)} 国 × {C.nation_card_count(t)} 张 = "
          f"{len(ns) * C.nation_card_count(t)} |")
    A("")
    A("字段说明：**费**=部署费用，**动**=行动费用，**攻/防**=攻击力/防御力，"
      "**W**=权重，**上限**=卡组同名可携带数。\n")

    for t in (R.TIER_MAIN, R.TIER_ALLY):
        A(f"## {R.TIER_NAME[t]}\n")
        for nat in C.nations_of(t):
            cards = [c for c in pool.values()
                     if c["country"] == nat["code"] and c["kind"] != R.KIND_HQ]
            cards.sort(key=lambda c: (c["weight"], RARITY_RANK[c["rarity"]],
                                      c["cost"], c["name"]))
            hq = next((c for c in hqs if c["country"] == nat["code"]), None)
            title = nat["name"] if nat["short"] == nat["name"] else f"{nat['name']}（{nat['short']}）"
            A(f"### {title} · {nat['style']} · {len(cards)} 张\n")
            kd = nat.get("kards")
            if kd:
                A(f"> KARDS 玩法参照：**{kd['ref']}** —— {kd['play']}\n")
            if hq:
                A(f"- **总部**：{hq['name']}（{R.HQ_DEFENSE} 防）\n")
            A("| # | 卡名 | 类型 | W | 稀有度 | 上限 | 费 | 动 | 攻/防 | 卡面 |")
            A("|---|---|---|---|---|---|---|---|---|---|")
            for i, c in enumerate(cards, 1):
                stat = f"{c['atk']}/{c['hp']}" if c["kind"] == R.KIND_UNIT else "—"
                body = body_text(c).replace("|", "／")
                A(f"| {i} | {c['name']} | {kind_name(c)} | {c['weight']:.1f} | "
                  f"{R.rarity_name(c['rarity'])} | {R.max_copies(c['rarity'])} | "
                  f"{c['cost']} | {c['op_cost'] or '—'} | {stat} | {body} |")
            A("")
    return "\n".join(L)


# ================================================================== HTML
CSS = """
:root{--bg:#0a0e17;--panel:#111827;--panel2:#1a2332;--line:#243044;--txt:#e6edf3;
--muted:#8b9bb4;--blue:#3b82f6;--gold:#f0b429;--red:#e5484d;--green:#30a46c}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font-size:13px;
font-family:"JetBrains Mono","Cascadia Code",Consolas,"Microsoft YaHei",monospace}
.wrap{max-width:1600px;margin:0 auto;padding:24px 20px 60px}
h1{font-size:20px;margin:0 0 4px;letter-spacing:2px}
h1::before{content:"▚ ";color:var(--blue)}
.sub{color:var(--muted);margin-bottom:14px;line-height:1.7}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--panel);
border:1px solid var(--line);border-radius:6px;padding:10px 12px;margin-bottom:12px;
position:sticky;top:0;z-index:5}
select,input{background:var(--panel2);color:var(--txt);border:1px solid var(--line);
border-radius:4px;padding:5px 7px;font-family:inherit;font-size:12px}
input{min-width:180px}
.count{color:var(--muted);margin-left:auto}
table{width:100%;border-collapse:collapse;background:var(--panel);
border:1px solid var(--line);border-radius:6px;overflow:hidden}
th{background:var(--panel2);color:var(--blue);text-align:left;padding:7px 9px;
font-size:12px;white-space:nowrap;border-bottom:1px solid var(--line);position:sticky;top:56px}
td{padding:6px 9px;border-bottom:1px solid rgba(36,48,68,.55);vertical-align:top;line-height:1.55}
tbody tr:hover{background:rgba(59,130,246,.07)}
.elite{color:var(--gold);font-weight:600}
.special{color:#c084fc}
.limited{color:#60a5fa}
.standard{color:var(--muted)}
.ramp{color:var(--gold)}
.brk{color:var(--red)}
.van{color:#7c8899;font-style:italic}
.nat{color:var(--txt);font-weight:600}
.foot{margin-top:26px;color:var(--muted);font-size:12px;border-top:1px solid var(--line);padding-top:10px}
"""

JS = """
const rows = Array.from(document.querySelectorAll('#tb tbody tr'));
const F = {q:'', tier:'', nat:'', w:'', rar:'', kind:'', van:''};
function apply() {
  let n = 0;
  rows.forEach(tr => {
    const ok = (!F.q || tr.dataset.s.includes(F.q.toLowerCase()))
      && (!F.tier || tr.dataset.tier === F.tier)
      && (!F.nat || tr.dataset.nat === F.nat)
      && (!F.w || tr.dataset.w === F.w)
      && (!F.rar || tr.dataset.rar === F.rar)
      && (!F.kind || tr.dataset.kind === F.kind)
      && (!F.van || tr.dataset.van === F.van);
    tr.style.display = ok ? '' : 'none';
    if (ok) n++;
  });
  document.querySelector('#cnt').textContent = '显示 ' + n + ' / ' + rows.length + ' 张';
}
function bind(id, key) {
  document.querySelector(id).addEventListener('input', e => { F[key] = e.target.value.trim().toLowerCase(); apply(); });
}
bind('#fq', 'q');
['#ftier','#fnat','#fw','#frar','#fkind','#fvan'].forEach((id, i) => {
  const key = ['tier','nat','w','rar','kind','van'][i];
  document.querySelector(id).addEventListener('change', e => { F[key] = e.target.value; apply(); });
});
apply();
"""


def build_html(pool, hqs, nats):
    total = len([c for c in pool.values() if c["kind"] != R.KIND_HQ])
    cards = sorted_cards(pool)
    nat_opts = "".join(
        f'<option value="{n["code"]}">{html.escape(n["name"])}</option>' for n in nats)
    rows = []
    for c in cards:
        body = body_text(c)
        cls = c["rarity"]
        ramp = "★跳费" in body
        brk = "★炸槽" in body
        body_h = html.escape(body)
        if ramp:
            body_h = body_h.replace("★跳费", '<b class="ramp">★跳费</b>')
        if brk:
            body_h = body_h.replace("★炸槽", '<b class="brk">★炸槽</b>')
        if c.get("vanilla"):
            body_h = f'<span class="van">{body_h}</span>'
        stat = f"{c['atk']}/{c['hp']}" if c["kind"] == R.KIND_UNIT else "—"
        search = f"{c['name']} {c.get('country_name','')} {kind_name(c)} {body}".lower()
        rows.append(
            f'<tr data-s="{html.escape(search)}" data-tier="{c["tier"]}" '
            f'data-nat="{c["country"]}" data-w="{c["weight"]:.1f}" '
            f'data-rar="{c["rarity"]}" data-kind="{c["kind"]}" '
            f'data-van="{"1" if c.get("vanilla") else "0"}">'
            f'<td class="nat">{html.escape(c.get("country_name", ""))}</td>'
            f'<td>{html.escape(c["name"])}</td>'
            f'<td>{html.escape(kind_name(c))}</td>'
            f'<td>{c["weight"]:.1f}</td>'
            f'<td class="{cls}">{R.rarity_name(c["rarity"])}</td>'
            f'<td>{R.max_copies(c["rarity"])}</td>'
            f'<td>{c["cost"]}</td>'
            f'<td>{c["op_cost"] or "—"}</td>'
            f'<td>{stat}</td>'
            f'<td>{body_h}</td></tr>')
    hq_rows = "".join(
        f'<li>{html.escape(h["name"])}（{R.HQ_DEFENSE} 防）</li>' for h in hqs)

    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2039 v2 完整卡牌列表</title><style>{CSS}</style></head>
<body><div class="wrap">
<h1>2039 v2 完整卡牌列表</h1>
<div class="sub">共 <b>{total}</b> 张战斗卡 + {len(hqs)} 张总部 ·
按国家分组，可用下方筛选器按 分级 / 国家 / 权重 / 稀有度 / 类型 / 白板 过滤，或搜索卡名与卡面文本。<br>
<b class="ramp">★跳费</b> = 永久获得指挥点槽；<b class="brk">★炸槽</b> = 摧毁敌方指挥点槽；
<span class="van">白板</span> = 无关键词、无效果的纯身材单位（照搬 KARDS 基准线）。</div>
<div class="bar">
  <select id="ftier"><option value="">全部分级</option>
    <option value="main">主国</option><option value="ally">盟国</option></select>
  <select id="fnat"><option value="">全部国家</option>{nat_opts}</select>
  <select id="fw"><option value="">全部权重</option>
    {"".join(f'<option value="{w:.1f}">权重 {w:.1f}</option>' for w in R.WEIGHTS)}</select>
  <select id="frar"><option value="">全部稀有度</option>
    {"".join(f'<option value="{r}">{R.rarity_name(r)}</option>' for r in R.RARITY_ORDER)}</select>
  <select id="fkind"><option value="">全部类型</option>
    <option value="unit">单位</option><option value="order">指令</option>
    <option value="countermeasure">反制</option></select>
  <select id="fvan"><option value="">全部单位</option>
    <option value="1">仅白板单位</option><option value="0">排除白板</option></select>
  <input id="fq" placeholder="搜索卡名 / 关键词 / 效果…">
  <span class="count" id="cnt"></span>
</div>
<table id="tb"><thead><tr>
  <th>国家</th><th>卡名</th><th>类型</th><th>W</th><th>稀有度</th><th>上限</th>
  <th>费</th><th>动</th><th>攻/防</th><th>卡面（关键词 / 效果 / 指令）</th>
</tr></thead><tbody>{"".join(rows)}</tbody></table>
<div class="foot">总部卡：{hq_rows and "<ul>" + hq_rows + "</ul>" or "—"}
<br>2039 v2 · 完整卡牌列表 · 由 scripts/gen_cardlist.py 生成 · 数据源 data/cards_v2.json</div>
</div><script>{JS}</script></body></html>"""


def build_csv(pool, path):
    cards = sorted_cards(pool)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "卡名", "国家", "国家代码", "分级", "权重", "稀有度", "同名上限",
                    "类型", "单位类型", "费用", "行动费", "攻击", "防御", "关键词",
                    "白板", "卡面"])
        for c in cards:
            w.writerow([c["id"], c["name"], c.get("country_name", ""), c["country"],
                        R.TIER_NAME[c["tier"]], f"{c['weight']:.1f}",
                        R.rarity_name(c["rarity"]), R.max_copies(c["rarity"]),
                        R.KIND_NAME.get(c["kind"], c["kind"]),
                        c.get("unit_type_name") or "", c["cost"], c["op_cost"],
                        c["atk"], c["hp"], kw_text(c),
                        "是" if c.get("vanilla") else "", body_text(c)])


def main():
    pool = D.load_pool()
    hqs = [c for c in pool.values() if c["kind"] == R.KIND_HQ]

    md = build_markdown(pool, hqs)
    md_path = os.path.join(ROOT, f"2039_完整卡牌列表_{DATE}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    print("写入", md_path, len(md), "字符")

    hp = os.path.join(ROOT, "v2_web", "cards.html")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(build_html(pool, hqs, C.ALL_NATIONS))
    print("写入", hp)

    cp = os.path.join(ROOT, "data", "cards_v2.csv")
    build_csv(pool, cp)
    print("写入", cp)


if __name__ == "__main__":
    main()
