# -*- coding: utf-8 -*-
"""
2039 v2 国家数据
=============================
主国(6) / 盟国(8) 两分类。副国已于 2026-11-28 整体移除（国家、卡牌、构筑与 UI 全部下线）。
卡数配额（精英:特殊:优秀:普通）：
    主国 5:10:15:20  = 50 张（每权重 1:2:3:4 = 10 张）
    盟国 0:5 :8 :12  = 25 张（每权重 5 张）
"""

from . import rules as R

# ------------------------------------------------------------------ 主国
# kards 字段：该主国在 KARDS 中的玩法参照（只参照玩法，不参照现实原型）
MAIN_NATIONS = [
    {"code": "baqian",  "name": "白迁",                 "short": "白迁",
     "army": "禁卫军", "color": "#c0392b",
     "focus": [R.UNIT_INFANTRY, R.UNIT_FIGHTER, R.UNIT_TANK],
     "style": "大战略步兵与空中优势",
     "kards": {"ref": "德国", "play": "装甲突击 / 闪击 / 高效单位"}},
    {"code": "wuhei",   "name": "无黑共和国",           "short": "无黑",
     "army": "人民军", "color": "#2c3e50",
     "focus": [R.UNIT_INFANTRY, R.UNIT_FIGHTER, R.UNIT_BOMBER],
     "style": "工业洪流 · 动员成长与空中优势",
     "kards": {"ref": "美国", "play": "工业洪流 / 动员成长 / 空中优势 / 指挥点扩张"}},
    {"code": "najia",   "name": "拿加共和国",           "short": "拿加",
     "army": "远征军", "color": "#16a085",
     "focus": [R.UNIT_INFANTRY, R.UNIT_TANK, R.UNIT_ARTILLERY],
     "style": "人海重甲 · 大纵深炮兵",
     "kards": {"ref": "苏联", "play": "人海步兵 / 重甲 / 大纵深炮兵"}},
    {"code": "dalei",   "name": "大累共和国",           "short": "大累",
     "army": "工农赤卫", "color": "#d35400",
     "focus": [R.UNIT_BOMBER, R.UNIT_TANK, R.UNIT_INFANTRY],
     "style": "战略轰炸与正面推进",
     "kards": {"ref": "日本", "play": "狂热冲锋 / 亡计 / 以指挥点槽换收益"}},
    {"code": "yixiwei", "name": "伊希维亚及爱尔兰联邦", "short": "伊希维亚",
     "army": "联邦军", "color": "#27ae60",
     "focus": [R.UNIT_INFANTRY, R.UNIT_FIGHTER, R.UNIT_BOMBER],
     "style": "海空一体 · 防守反击",
     "kards": {"ref": "英国", "play": "防守反击 / 烟幕与守护 / 海空一体"}},
    {"code": "moguo",   "name": "末国",                 "short": "末国",
     "army": "皇家军", "color": "#8e44ad",
     "focus": [R.UNIT_ARTILLERY, R.UNIT_TANK, R.UNIT_BOMBER],
     "style": "远洋炮击与装甲突击",
     "kards": {"ref": "自拟（德国 + 英国）", "play": "装甲突击 + 战略轰炸"}},
]

# ------------------------------------------------------------------ 盟国
ALLY_NATIONS = [
    {"code": "putaoya",  "name": "葡萄牙共和国",           "short": "葡萄牙",
     "army": "共和国卫队", "color": "#2e8b57",
     "focus": [R.UNIT_ARTILLERY, R.UNIT_INFANTRY, R.UNIT_BOMBER], "style": "海岸炮兵与大西洋护航"},
    {"code": "deyizhi",  "name": "德意志联邦",             "short": "德意志",
     "army": "联邦国防军", "color": "#7f8c8d",
     "focus": [R.UNIT_TANK, R.UNIT_FIGHTER, R.UNIT_INFANTRY], "style": "装甲矛头"},
    {"code": "danbei",   "name": "丹北王国",               "short": "丹北",
     "army": "王家军", "color": "#2980b9",
     "focus": [R.UNIT_INFANTRY, R.UNIT_ARTILLERY, R.UNIT_HELICOPTER], "style": "海峡防御"},
    {"code": "yidali",   "name": "意大利联邦共和国",       "short": "意大利",
     "army": "联邦军", "color": "#1abc9c",
     "focus": [R.UNIT_INFANTRY, R.UNIT_BOMBER, R.UNIT_TANK], "style": "地中海机动"},
    {"code": "gangbiya", "name": "冈比亚共和国",           "short": "冈比亚",
     "army": "国民卫队", "color": "#f39c12",
     "focus": [R.UNIT_INFANTRY, R.UNIT_HELICOPTER, R.UNIT_ARTILLERY], "style": "轻装快反"},
    {"code": "aiji",     "name": "埃及共和国",             "short": "埃及",
     "army": "共和国军", "color": "#e67e22",
     "focus": [R.UNIT_TANK, R.UNIT_ARTILLERY, R.UNIT_INFANTRY], "style": "沙漠装甲"},
    {"code": "bolan",    "name": "波兰共和国",             "short": "波兰",
     "army": "共和国军", "color": "#c0392b",
     "focus": [R.UNIT_INFANTRY, R.UNIT_TANK, R.UNIT_FIGHTER], "style": "平原反冲击"},
    {"code": "nansilafu", "name": "南斯拉夫社会主义联邦",  "short": "南斯拉夫",
     "army": "人民军", "color": "#34495e",
     "focus": [R.UNIT_INFANTRY, R.UNIT_ARTILLERY, R.UNIT_HELICOPTER], "style": "山地游击"},
]

ALL_NATIONS = (
    [dict(n, tier=R.TIER_MAIN) for n in MAIN_NATIONS]
    + [dict(n, tier=R.TIER_ALLY) for n in ALLY_NATIONS]
)

NATION_BY_CODE = {n["code"]: n for n in ALL_NATIONS}


def nation(code: str) -> dict:
    return NATION_BY_CODE[code]


def nations_of(tier: str) -> list:
    return [n for n in ALL_NATIONS if n["tier"] == tier]


# ------------------------------------------------------------------ 配额
def quota(tier: str, weight: float) -> dict:
    """某等级某权重下，各稀有度的卡数（副国等历史等级返回空）"""
    if tier == R.TIER_MAIN:
        return dict(R.MAIN_PER_WEIGHT)
    if tier == R.TIER_ALLY:
        return dict(R.ALLY_PER_WEIGHT[weight])
    return {}


def nation_card_count(tier: str) -> int:
    if tier == R.TIER_MAIN:
        return 50
    if tier == R.TIER_ALLY:
        return 25
    return 0


def nation_rarity_count(tier: str) -> dict:
    """该等级国家各稀有度总卡数（精英:特殊:优秀:普通）"""
    tot = {"elite": 0, "special": 0, "limited": 0, "standard": 0}
    for w in R.WEIGHTS:
        for k, v in quota(tier, w).items():
            tot[k] += v
    return tot


if __name__ == "__main__":
    for t in (R.TIER_MAIN, R.TIER_ALLY):
        print(R.TIER_NAME[t], nation_card_count(t), nation_rarity_count(t))
