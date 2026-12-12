# -*- coding: utf-8 -*-
"""
M4-A 权威 21 国数据（2026-09-05 全部升为主国，无附庸）
───────────────────────────────────────────────────
- 21 主国（原 12 主国 + 9 附庸，2026-09-05 拍板全部升主国，附庸概念移除）
- 已删：拿加 T4（原 ID 20）
- 已改：冈比亚(29) → 埃及和冈比亚（协约）
- tier 不再是国家固定属性，由主站研发反算（决策 3），此处不再硬编码封顶
"""

# 12 兵种（对齐卡牌总表 / M2）
CATEGORIES = [
    "infantry", "light_tank", "medium_tank", "heavy_tank",
    "missile", "submarine", "carrier", "battleship",
    "aa_gun", "at_gun", "fighter", "bomber",
]

CATEGORY_NAMES = {
    "infantry": "步兵", "light_tank": "轻型坦克", "medium_tank": "中型坦克",
    "heavy_tank": "重型坦克", "missile": "导弹", "submarine": "潜艇",
    "carrier": "航空母舰", "battleship": "战列舰", "aa_gun": "防空炮",
    "at_gun": "反坦克炮", "fighter": "战斗机", "bomber": "轰炸机",
}

# (id, 名, 目录名, 阵营, 是否主国, 附庸于)
# 阵营: covenant=协约 / ally=同盟 / neutral=中立
COUNTRIES_21 = [
    # ── 协约 6 主国 ──
    (13, "白迁共制共和国", "baqian",     "covenant", True,  None),
    (14, "伊希维亚",       "yixiweiya",  "covenant", True,  None),
    (16, "拿加共和国",     "naga",       "covenant", True,  None),
    (18, "末国",           "moguo",      "covenant", True,  None),
    (21, "丹北王国",       "danbei",     "covenant", True,  None),
    (28, "无黑共和国",     "wuheigong",  "covenant", True,  None),
    # ── 同盟 4 主国 ──
    (17, "大累国",         "dalei",      "ally",     True,  None),
    (22, "加大共和国",     "jiada",      "ally",     True,  None),
    (24, "墨东哥共和国",   "modongge",   "ally",     True,  None),
    (32, "巴西",           "baxi",       "ally",     True,  None),
    # ── 中立 2 主国 ──
    (25, "矿国",           "kuangguo",   "neutral",  True,  None),
    (26, "戴荷兰国",       "daihelan",   "neutral",  True,  None),
    # ── 原附庸 9 国（2026-09-05 全部升主国，附庸概念移除）──
    (15, "葡萄牙",         "putaoya",      "covenant", True, None),
    (33, "是哈马",         "shihama",      "covenant", True, None),
    (34, "意大利共和国",   "yidali",       "covenant", True, None),
    (35, "印度",           "yindu",        "covenant", True, None),
    (29, "埃及和冈比亚",   "egypt_gambia", "covenant", True, None),
    (19, "无黑人民",       "wuhei_renmin", "ally",     True, None),
    (23, "北末国",         "beimo",        "ally",     True, None),
    (31, "南非联邦",       "nanfei",       "ally",     True, None),
    (27, "卡塔赫纳",       "katahena",     "neutral",  True, None),
]

MAIN_COUNTRY_IDS = {c[0] for c in COUNTRIES_21 if c[4]}
VASSAL_OF = {c[0]: c[5] for c in COUNTRIES_21 if c[5] is not None}
COUNTRY_DIR = {c[0]: c[2] for c in COUNTRIES_21}
COUNTRY_NAME = {c[0]: c[1] for c in COUNTRIES_21}
ALIGNMENT_OF = {c[0]: c[3] for c in COUNTRIES_21}
ALL_COUNTRY_IDS = {c[0] for c in COUNTRIES_21}


def get_card_countries(user_country_id: int) -> list[int]:
    """
    L1-L4 卡池范围：本国。
    2026-09-05 起全部 21 国均为主国，无附庸，故范围 = 玩家本国。
    """
    return [user_country_id]
