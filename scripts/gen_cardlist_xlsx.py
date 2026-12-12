"""
2039 v2 完整卡牌列表 → Excel 工作簿
==================================================
输出：桌面 / 2039_v2_完整卡牌列表.xlsx

Sheet 结构：
    ① 总览        核心规则 + 全池统计
    ② 卡牌总表    全部卡牌（冻结首行 + 自动筛选）
    ③ 白板单位    无关键词无效果的纯身材单位
    ④ 身材基准表  白板手感表（单位类型 × 费用）
    ⑤ 国家统计    每个国家的卡牌数量分布
    ⑥ 稀有度规则  稀有度 / 权重 / 同名上限 / 卡包概率
"""

import json
import os
import sys
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.core import cardclass as CC          # noqa: E402
from game.core import countries as C           # noqa: E402
from game.core import progression as P         # noqa: E402
from game.core import rules as R               # noqa: E402
from game.core import vanilla as V             # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POOL_PATH = os.path.join(ROOT, "data", "cards_v2.json")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
OUT_PATH = os.path.join(DESKTOP, "2039_v2_完整卡牌列表.xlsx")

# ------------------------------------------------------------------ 样式
C_HEAD = "1F2A38"     # 表头底色（深色，对齐主站终端风）
C_HEAD2 = "2C3A4C"    # 次级表头
C_BAND = "F2F5F8"     # 隔行底纹
C_ACCENT = "C8A45C"   # 强调色（米金）
COLOR_MAP = {
    "elite": "F5E6C8", "special": "E8DDF5", "limited": "D9E8F5", "standard": "ECECEC",
}
TIER_NAME = {"main": "主国", "ally": "盟国"}

THIN = Side(style="thin", color="BFCBD8")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def head_row(ws, headers, row=1, fill=C_HEAD):
    """写表头行"""
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=row, column=i, value=h)
        c.font = Font(name="微软雅黑", size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=fill)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[row].height = 22


def put(ws, r, values, fill=None, bold=False, wrap_cols=()):
    """写一行数据"""
    for i, v in enumerate(values, 1):
        c = ws.cell(row=r, column=i, value=v)
        c.font = Font(name="微软雅黑", size=10, bold=bold)
        c.border = BORDER
        c.alignment = Alignment(
            horizontal="left", vertical="center",
            wrap_text=(i in wrap_cols))
        if fill:
            c.fill = PatternFill("solid", fgColor=fill)
    return r + 1


def widths(ws, spec):
    for col, w in spec.items():
        ws.column_dimensions[col].width = w


# ------------------------------------------------------------------ 数据
def load():
    with open(POOL_PATH, encoding="utf-8") as f:
        return json.load(f)


def short_name(nation_code):
    n = C.NATION_BY_CODE.get(nation_code, {})
    return n.get("name", nation_code)


def tier_of(card):
    return TIER_NAME.get(card.get("tier"), card.get("tier", ""))


def kw_text(card):
    kws = card.get("keywords") or []
    params = card.get("params") or {}
    out = []
    for k in kws:
        name = R.KW_NAME.get(k, k)
        if k in params:
            name += f" {params[k]}"
        out.append(name)
    return "、".join(out)


def effect_text(card):
    """效果脚本简述（部署 / 亡计 / 抽取）"""
    effs = card.get("effects") or []
    if not effs:
        return ""
    from game.core import effects as E
    parts = []
    trigger_name = {"deploy": "部署", "death": "亡计", "draw": "抽取"}
    for e in effs:
        trig = trigger_name.get(e.get("trigger"), e.get("trigger"))
        try:
            desc = E.describe_effects([e])
        except Exception:
            desc = ""
        desc = desc.replace(f"{trig}：", "")
        parts.append(f"【{trig}】{desc}")
    return " ".join(parts)


def card_rows(cards):
    rows = []
    for c in cards:
        rows.append([
            c["id"], c["name"], short_name(c["country"]), c["country"],
            tier_of(c), c.get("weight"), R.RARITY[c["rarity"]]["name"],
            R.RARITY[c["rarity"]]["max_copies"],
            R.KIND_NAME.get(c["kind"], c["kind"]),
            c.get("unit_type_name") or "—",
            c["cost"], c.get("op_cost", 0),
            c.get("atk", 0), c.get("hp", 0),
            kw_text(c) or "—",
            "是" if c.get("vanilla") else "",
            effect_text(c) or c.get("text", ""),
        ])
    return rows


# ------------------------------------------------------------------ Sheet ①总览
def sheet_overview(wb, cards, title="总览"):
    ws = wb.create_sheet(title)
    widths(ws, {"A": 26, "B": 16, "C": 16, "D": 16, "E": 16, "F": 16, "G": 40})
    ws.sheet_view.showGridLines = False
    r = 1

    t = ws.cell(row=r, column=1, value="2039 v2 · 卡牌总览")
    t.font = Font(name="微软雅黑", size=16, bold=True, color=C_HEAD)
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
    ws.row_dimensions[r].height = 30
    r += 1
    sub = ws.cell(row=r, column=1,
                  value=f"生成时间 {datetime.now():%Y-%m-%d %H:%M}　|　数据源 data/cards_v2.json")
    sub.font = Font(name="微软雅黑", size=9, color="7A8896")
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=7)
    r += 2

    # 核心规则
    ws.cell(row=r, column=1, value="核心规则").font = Font(
        name="微软雅黑", size=12, bold=True, color=C_ACCENT)
    r += 1
    head_row(ws, ["项目", "数值", "说明"], row=r)
    r += 1
    van = [c for c in cards if c.get("vanilla")]
    rules = [
        ("卡组构筑", f"{R.DECK_SIZE} 张 + 总部", "主国 ≥20、盟国 ≤15，最多带 2 个盟国"),
        ("总部防御", R.HQ_DEFENSE, "总部防御归零即败"),
        ("指挥点槽上限", R.KREDIT_CAP, "每回合补满；★跳费可永久 +槽"),
        ("通用货币", R.CURRENCY_NAME, f"普通卡包 {R.PACK_PRICE} / 国家卡包 {R.PACK_NATION_PRICE}"),
        ("每包张数", R.PACK_SIZE, "必出优秀+；每张精英约 3%"),
        ("同名上限", "精英1 / 特殊2 / 优秀3 / 普通4", "同名卡达到上限后移出卡包候选池"),
        ("卡牌总数", len(cards), f"全部收录于「② 卡牌总表」，按稀有度由高到低排列"),
        ("白板单位", len(van), f"无关键词无效果；最高 {V.MAX_VANILLA_COST} 费"),
    ]
    for a, b, cc in rules:
        r = put(ws, r, [a, b, cc], wrap_cols=(3,))
    r += 1

    # 按种类
    ws.cell(row=r, column=1, value="分布统计").font = Font(
        name="微软雅黑", size=12, bold=True, color=C_ACCENT)
    r += 1
    head_row(ws, ["分类", "数量", "占比"], row=r)
    r += 1
    total = len(cards)

    def block(title, pairs, denom=None):
        """denom 默认用全池数量；单位类等子集应传自己的分母"""
        nonlocal r
        d = denom or total
        ws.cell(row=r, column=1, value=title).font = Font(name="微软雅黑", size=10, bold=True)
        ws.cell(row=r, column=1).fill = PatternFill("solid", fgColor=C_BAND)
        ws.cell(row=r, column=2).fill = PatternFill("solid", fgColor=C_BAND)
        ws.cell(row=r, column=3).fill = PatternFill("solid", fgColor=C_BAND)
        r += 1
        for k, v in pairs:
            r = put(ws, r, [k, v, f"{v / d:.1%}"])

    kinds = {}
    for c in cards:
        kinds[R.KIND_NAME.get(c["kind"], c["kind"])] = kinds.get(R.KIND_NAME.get(c["kind"], c["kind"]), 0) + 1
    block("按种类", sorted(kinds.items(), key=lambda x: -x[1]))

    rar = {}
    for c in cards:
        rar[R.RARITY[c["rarity"]]["name"]] = rar.get(R.RARITY[c["rarity"]]["name"], 0) + 1
    block("按稀有度", [(R.RARITY[k]["name"], rar.get(R.RARITY[k]["name"], 0))
                      for k in R.RARITY_ORDER])

    tier = {}
    for c in cards:
        tier[tier_of(c)] = tier.get(tier_of(c), 0) + 1
    block("按国家等级", [(k, tier.get(k, 0)) for k in ("主国", "盟国")])

    cost = {}
    for c in cards:
        if c["kind"] == "unit":
            cost[c["cost"]] = cost.get(c["cost"], 0) + 1
    n_unit = sum(cost.values())
    block("单位按费用（占单位数）", [(f"{k} 费", cost.get(k, 0)) for k in sorted(cost)],
          denom=n_unit)
    van_ncost = {}
    for c in cards:
        if c.get("vanilla"):
            van_ncost[c["cost"]] = van_ncost.get(c["cost"], 0) + 1
    block("白板按费用", [(f"{k} 费", van_ncost.get(k, 0)) for k in sorted(van_ncost)],
          denom=sum(van_ncost.values()))
    r += 1

    # 六主国玩法参照
    ws.cell(row=r, column=1, value="六主国 ↔ KARDS 玩法参照").font = Font(
        name="微软雅黑", size=12, bold=True, color=C_ACCENT)
    r += 1
    head_row(ws, ["2039 主国", "KARDS 玩法参照", "侧重", "卡数", "", "", ""], row=r)
    r += 1
    for n in C.nations_of(R.TIER_MAIN):
        cnt = sum(1 for c in cards if c["country"] == n["code"])
        kards = n.get("kards", {})
        if isinstance(kards, dict):
            ref, play = kards.get("ref", ""), kards.get("play", "")
        else:
            ref, play = "", ""
        r = put(ws, r, [n["name"], ref, play, cnt, "", "", ""], wrap_cols=(3,))
    return ws


# ------------------------------------------------------------------ Sheet ②卡牌总表
HEADERS_2 = ["ID", "卡名", "国家", "国家代码", "分级", "权重", "稀有度", "同名上限",
             "种类", "单位类型", "部署费", "行动费", "攻击", "防御", "关键词", "白板", "卡面说明"]
WIDTHS_2 = {"A": 24, "B": 26, "C": 22, "D": 12, "E": 8, "F": 7, "G": 8, "H": 9,
            "I": 8, "J": 10, "K": 8, "L": 8, "M": 7, "N": 7, "O": 20, "P": 6, "Q": 60}


RKEY_BY_NAME = {v["name"]: k for k, v in R.RARITY.items()}
RKIND_ORDER = {R.KIND_NAME[k]: i for i, k in
               enumerate(("hq", "unit", "order", "countermeasure"))}


def sheet_all(wb, cards, title, filt=None, subtitle="", order_by="rarity"):
    """
    卡牌明细表。
    order_by = "rarity"：稀有度由高到低（精英 → 特殊 → 优秀 → 普通），
                          同稀有度内按 种类 → 国家 → 部署费 → 卡名
               "cost"  ：按 部署费 → 单位类型 → 国家（白板表用）
    """
    ws = wb.create_sheet(title)
    widths(ws, WIDTHS_2)
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "C2"

    if subtitle:
        ws.cell(row=1, column=1, value=subtitle).font = Font(
            name="微软雅黑", size=9, color="7A8896")
        head_row(ws, HEADERS_2, row=2)
        start = 3
    else:
        head_row(ws, HEADERS_2, row=1)
        start = 2

    rows = card_rows(cards) if filt is None else card_rows([c for c in cards if filt(c)])

    def key(r):
        rk = RKEY_BY_NAME[r[6]]
        return (-R.RARITY[rk]["rank"], RKIND_ORDER.get(r[8], 9), r[2], r[10], r[1])

    if order_by == "rarity":
        rows.sort(key=key)
    else:
        rows.sort(key=lambda r: (r[10], r[9], r[2], r[1]))

    prev_rank = None
    for i, row in enumerate(rows, start):
        rk = RKEY_BY_NAME[row[6]]
        put(ws, i, row, wrap_cols=(17,))
        ws.cell(row=i, column=7).fill = PatternFill("solid", fgColor=COLOR_MAP[rk])
        # 稀有度分段：每段第一行加粗上框线，方便在 Excel 里一眼分层
        if prev_rank is not None and R.RARITY[rk]["rank"] != prev_rank:
            for col in range(1, 18):
                ws.cell(row=i, column=col).border = Border(
                    left=THIN, right=THIN, bottom=THIN,
                    top=Side(style="medium", color=C_ACCENT))
        prev_rank = R.RARITY[rk]["rank"]
    ws.auto_filter.ref = f"A{start - 1}:Q{start + len(rows) - 1}"
    return ws, len(rows)


# ------------------------------------------------------------------ Sheet ④身材基准表
def sheet_baseline(wb, title="身材基准表"):
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "B3"
    ws.cell(row=1, column=1,
            value=f"白板单位手感表（单位类型 × 部署费用）　|　白板只到 {V.MAX_VANILLA_COST} 费，"
                  f"5 费以上仅作带词条卡的折算标尺").font = Font(
        name="微软雅黑", size=10, bold=True, color=C_ACCENT)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)

    head_row(ws, ["费用", "行动费"] + [R.UNIT_TYPES[u]["name"] for u in R.UNIT_TYPE_LIST] + ["说明"], row=2)
    for i, c in enumerate(range(1, 11), 3):
        vals = [c, V.OP_COST[c]]
        for u in R.UNIT_TYPE_LIST:
            a, h, _ = V.vanilla_stats(u, c)
            vals.append(f"{a}/{h}")
        vals.append("白板" if c <= V.MAX_VANILLA_COST else "标尺（不产白板）")
        fill = COLOR_MAP["standard"] if c <= V.MAX_VANILLA_COST else C_BAND
        put(ws, i, vals, fill=fill)
    widths(ws, {"A": 8, "B": 9, "C": 12, "D": 12, "E": 12, "F": 12, "G": 12, "H": 12, "I": 20})

    r = 14
    ws.cell(row=r, column=1, value="锚点（KARDS 实测卡，格式 = 部署费 / 行动费 / 攻 / 防）").font = \
        Font(name="微软雅黑", size=11, bold=True, color=C_ACCENT)
    r += 1
    head_row(ws, ["数值串", "实卡", "说明", "", "", "", "", "", ""], row=r, fill=C_HEAD2)
    r += 1
    anchors = [
        ("1/1/2/2", "KARDS 1 费步兵", "1 费行动 1 的 2/2，步兵的备选身材"),
        ("1/0/1/2", "德国第一步兵团", "行动费 0（免费行动）换低身材"),
        ("3/1/3/6", "第 980 国民掷弹兵团", "公认的 3 费步兵标准白板身材"),
        ("4/1/6/7", "由美国「466 烟幕」反推", "第 104 步兵团 4 费 6/6 带烟幕，去掉烟幕 = 6/7"),
        ("1/1/1/3", "KARDS 格斗士", "战斗机 1 费特例 1/3"),
        ("2/1/2/2", "KARDS 野猫", "战斗机 2 费特例 2/2"),
        ("3/1/2/2", "KARDS 轰炸机", "轰炸机 3 费基准 2/2"),
    ]
    for a, b, c in anchors:
        r = put(ws, r, [a, b, c, "", "", "", "", "", ""], wrap_cols=(3,))
    return ws


# ------------------------------------------------------------------ Sheet ⑤国家统计
def sheet_nations(wb, cards, title="国家统计"):
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "B3"
    ws.cell(row=1, column=1, value="各国卡牌数量分布（稀有度 × 国家等级）").font = \
        Font(name="微软雅黑", size=11, bold=True, color=C_ACCENT)
    head_row(ws, ["国家", "等级", "KARDS 参照"] + [R.RARITY[k]["name"] for k in R.RARITY_ORDER]
             + ["合计", "白板"], row=2)
    r = 3
    for tier_key, label in ((R.TIER_MAIN, "主国"), (R.TIER_ALLY, "盟国")):
        for n in C.nations_of(tier_key):
            cs = [c for c in cards if c["country"] == n["code"]]
            counts = [sum(1 for c in cs if c["rarity"] == k) for k in R.RARITY_ORDER]
            van_n = sum(1 for c in cs if c.get("vanilla"))
            kards = n.get("kards", {})
            ref = kards.get("ref", "") if isinstance(kards, dict) else ""
            fill = {"主国": COLOR_MAP["limited"], "盟国": COLOR_MAP["special"]}[label]
            r = put(ws, r, [n["name"], label, ref] + counts + [len(cs), van_n], fill=fill)
    # 合计行
    all_c = [sum(1 for c in cards if c["rarity"] == k) for k in R.RARITY_ORDER]
    r = put(ws, r, ["合计", "", ""] + all_c + [len(cards),
            sum(1 for c in cards if c.get("vanilla"))], bold=True, fill=C_BAND)
    widths(ws, {"A": 24, "B": 8, "C": 18, "D": 8, "E": 8, "F": 8, "G": 8, "H": 9, "I": 8})
    return ws


# ------------------------------------------------------------------ Sheet ⑥稀有度规则
def sheet_rarity(wb, title="稀有度规则"):
    ws = wb.create_sheet(title)
    ws.sheet_view.showGridLines = False
    ws.cell(row=1, column=1, value="稀有度 · 权重 · 卡包规则").font = \
        Font(name="微软雅黑", size=11, bold=True, color=C_ACCENT)

    head_row(ws, ["稀有度", "同名上限", "卡包出率（权重1.0）", "卡包出率（权重5.0）", "说明"],
             row=2)
    ws.column_dimensions["A"].width = 12
    widths(ws, {"B": 10, "C": 18, "D": 18, "E": 46})

    r = 3
    for k in R.RARITY_ORDER:
        info = R.RARITY[k]
        note = {
            "elite": "一卡流，卡组里最多 1 张",
            "special": "核心牌，最多 2 张",
            "limited": "骨架牌，最多 3 张",
            "standard": "铺量牌 / 白板，最多 4 张",
        }[k]
        r = put(ws, r, [info["name"], info["max_copies"],
                        f"{P.PACK_ODDS[1.0][k]:.0%}", f"{P.PACK_ODDS[5.0][k]:.0%}", note],
                fill=COLOR_MAP[k], wrap_cols=(5,))

    r += 1
    ws.cell(row=r, column=1, value="各权重档的产出配比（每国家）").font = \
        Font(name="微软雅黑", size=11, bold=True, color=C_ACCENT)
    r += 1
    head_row(ws, ["权重", "主国张数", "盟国张数", "单位典型费用"], row=r, fill=C_HEAD2)
    r += 1
    # 主国：每个权重都是 精英1 / 特殊2 / 优秀3 / 普通4
    main_each = sum(R.MAIN_PER_WEIGHT.values())
    for w in R.WEIGHTS:
        ap = sum(R.ALLY_PER_WEIGHT.get(w, {}).values())
        costs = CC.WEIGHT_TIER[w]["cost"]
        r = put(ws, r, [
            R.weight_label(w), main_each, ap, f"{min(costs)}~{max(costs)} 费",
        ])
    r = put(ws, r, [
        "合计", main_each * len(R.WEIGHTS),
        sum(sum(v.values()) for v in R.ALLY_PER_WEIGHT.values()), "",
    ], bold=True, fill=C_BAND)
    r += 1
    ws.cell(row=r, column=1,
            value=f"主国每权重 {R.MAIN_PER_WEIGHT}（各 ×5 权重 = 50 张）").font = \
        Font(name="微软雅黑", size=9, color="7A8896")

    r += 1
    ws.cell(row=r, column=1, value="卡包规则").font = \
        Font(name="微软雅黑", size=11, bold=True, color=C_ACCENT)
    r += 1
    head_row(ws, ["项目", "数值", "", "", "说明"], row=r, fill=C_HEAD2)
    r += 1
    pack = [
        ("每包张数", R.PACK_SIZE, "第 5 张保底「优秀+」"),
        ("普通卡包价格", R.PACK_PRICE, R.CURRENCY_NAME),
        ("国家卡包价格", R.PACK_NATION_PRICE, f"{R.CURRENCY_NAME}（锁定单一国家）"),
        ("精英单卡概率", "≈3%", "实测 2.95~3.11%"),
        ("重复处理", "达上限才移出", "同名达到同名上限前仍会重复出现"),
    ]
    for a, b, c in pack:
        r = put(ws, r, [a, b, "", "", c], wrap_cols=(5,))

    if hasattr(P, "PITY_WEIGHTS"):
        r += 1
        ws.cell(row=r, column=1, value=f"保底张内部权重：{P.PITY_WEIGHTS}").font = \
            Font(name="微软雅黑", size=9, color="7A8896")
    return ws


# ------------------------------------------------------------------ 主流程
def main():
    cards = load()
    wb = Workbook()
    wb.remove(wb.active)

    n_van = sum(1 for c in cards if c.get("vanilla"))
    # 逐张明细放在最前面（打开文件先看到卡牌本身），统计类工作表排在后面
    _, n_all = sheet_all(
        wb, cards, "① 卡牌总表（全部）",
        subtitle=f"全部 {len(cards)} 张卡牌逐张列出（含 6 张总部），按稀有度由高到低排列："
                 f"精英 → 特殊 → 优秀 → 普通；同稀有度内按 种类 → 国家 → 部署费 → 卡名。"
                 f"已开启自动筛选，可按国家 / 单位类型 / 关键词自由过滤")
    _, n_vrow = sheet_all(wb, cards, "② 白板单位", filt=lambda c: c.get("vanilla"),
                          order_by="cost",
                          subtitle=f"白板 = 无关键词、无效果、纯身材，逐张列出共 {n_van} 张"
                                   f"（最高 {V.MAX_VANILLA_COST} 费）；按部署费排列")
    sheet_baseline(wb, "③ 身材基准表")
    sheet_nations(wb, cards, "④ 国家统计")
    sheet_rarity(wb, "⑤ 稀有度规则")
    sheet_overview(wb, cards, "⑥ 总览统计")
    wb.active = 0

    # 完整性自检：明细表行数必须等于卡池数量，一张都不能少
    problems = []
    if n_all != len(cards):
        problems.append(f"明细表 {n_all} 行 ≠ 卡池 {len(cards)} 张")
    if n_vrow != n_van:
        problems.append(f"白板表 {n_vrow} 行 ≠ 白板 {n_van} 张")
    ids = {c["id"] for c in cards}
    if len(ids) != len(cards):
        problems.append(f"卡池存在重复 ID（唯一 {len(ids)} / 共 {len(cards)}）")
    if problems:
        raise SystemExit("完整性校验失败：\n  " + "\n  ".join(problems))

    try:
        wb.save(OUT_PATH)
        path = OUT_PATH
    except PermissionError:
        # 目标文件正被 Excel 打开 → 写备选文件名，不让整趟生成白跑
        path = OUT_PATH.replace(".xlsx", f"_{datetime.now():%m%d_%H%M}.xlsx")
        wb.save(path)
        print(f"⚠ 原文件被占用（Excel 正开着），已改写到：{path}")

    print(f"写入 {path}")
    print(f"✓ 完整性校验通过：明细表 {n_all} 行 = 卡池 {len(cards)} 张，"
          f"白板 {n_vrow} 行，ID 唯一 {len(ids)}")
    print(f"工作表 {len(wb.sheetnames)} 个：{wb.sheetnames}")
    print("排序：稀有度由高到低（"
          + " → ".join(R.RARITY[k]["name"] for k in R.RARITY_ORDER) + "）")
    for k in R.RARITY_ORDER:
        n = sum(1 for c in cards if c["rarity"] == k)
        print(f"    {R.RARITY[k]['name']} {n} 张")


if __name__ == "__main__":
    main()
