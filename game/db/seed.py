"""
M2.5 游戏端 seed 数据
───────────────────────
主站 DB 缺失的表/字段，由游戏端硬编码补齐（不改主站）。
数据来源：M2 card_pool.json + 提示词常量。
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
# 自给自足：卡池数据源已从 m2_demo/ 迁入 game/db/data/，不再跨目录依赖
CARD_POOL = os.path.join(HERE, 'data', 'card_pool.json')

with open(CARD_POOL, 'r', encoding='utf-8') as f:
    _raw = json.load(f)

# ── 21 国映射（从 card_pool.json 提取，决策 4 删 20、29 改名）──
# _raw 是平铺卡列表, 按 country_id 去重；剔除 ID 20（拿加 T4 已删）
COUNTRIES = {}
for card in _raw:
    cid = card['country_id']
    if cid == 20:  # 决策 4：拿加 T4 已删
        continue
    if cid not in COUNTRIES:
        name = card['country_name']
        if cid == 29:  # 决策 4：冈比亚 → 埃及和冈比亚
            name = '埃及和冈比亚'
        COUNTRIES[cid] = {
            'name': name,
            'tier': card.get('tier', 4),
            'alignment': card.get('alignment', 'neutral'),
            'color_hex': card.get('color_hex', '#888888'),
            'economy': card.get('economy', 0),
        }

# ── 21 主国 ID 列表（2026-09-05 全部升主国，无附庸）────────────
MAIN_COUNTRY_IDS = {13, 14, 16, 18, 21, 28, 17, 22, 24, 32, 25, 26, 15, 33, 34, 35, 29, 19, 23, 31, 27}

# ── 附庸关系（2026-09-05 起无附庸，全部升主国，VASSAL_OF 置空）──
VASSAL_OF = {}

# ── 12 科技类别 ───────────────────────────────────────────────
TECH_CATEGORIES = [
    'infantry', 'light_tank', 'medium_tank', 'heavy_tank',
    'submarine', 'carrier', 'battleship', 'fighter', 'bomber',
    'missile', 'aa_gun', 'at_gun',
]

# ── 24 国 national_tech（从 M2 card_pool 反推）───────────────
# card_pool.json 中 cards[].tech_level = L1-L8
# 有该等级卡 → 该类别该等级已研发
def _build_national_tech():
    """从 card_pool.json 反推每国每类最高等级"""
    result = {}
    for card in _raw:
        cid = card['country_id']
        cat = card['category']
        lv = card['level']
        if cid not in result:
            result[cid] = {}
        if cat not in result[cid]:
            result[cid][cat] = set()
        result[cid][cat].add(lv)
    return {cid: {cat: sorted(list(lvs)) for cat, lvs in tech.items()} for cid, tech in result.items()}

NATIONAL_TECH = _build_national_tech()

# ── Tier 反算 ─────────────────────────────────────────────────
def calc_tier_from_tech(tech: dict) -> int:
    if not tech:
        return 4
    max_lv = max((max(v) for v in tech.values()), default=0)
    if max_lv >= 6: return 1
    elif max_lv >= 4: return 2
    elif max_lv >= 2: return 3
    else: return 4

# ── tech_addons（占位，提示词 13 种 effect_type）─────────────
# 暂时为空，等主站上线后再拉。这里留下结构供 sync 使用。
TECH_ADDONS = []  # M2.5 阶段暂空

# ── 游戏端 8 兵种类映射 ──────────────────────────────────────
GAME_CAT_MAP = {
    'infantry':    'infantry',
    'light_tank':  'tank',
    'medium_tank': 'tank',
    'heavy_tank':  'tank',
    'missile':     'missile',
    'submarine':   'naval',
    'carrier':     'naval',
    'battleship':  'naval',
    'aa_gun':      'aa',
    'at_gun':      'at',
    'fighter':     'air',
    'bomber':      'air',
}

EFFECT_TO_COLUMN = {
    'infantry_bonus': 'infantry',
    'tank_bonus':     'tank',
    'naval_bonus':    'naval',
    'air_bonus':      'air',
    'missile_bonus':  'missile',
    'at_gun_bonus':   'at',
    'defense_bonus':  'general',
    'speed_bonus':    'general',
    'military_rate':  'general',
}

# ── 全量 12 国（countries 表）补 alignment / economy ──────────
# 主站 countries 表无 alignment/economy 列，由游戏端补齐
FULL_COUNTRY_DATA = {
    # id: {alignment, economy(万亿), name(主站 actual)}
    1:  {'alignment': 'neutral',   'economy': 420000, 'name': '中华联邦'},
    2:  {'alignment': 'alliance',  'economy': 280000, 'name': '美利坚合众国'},
    3:  {'alignment': 'neutral',   'economy':  38000, 'name': '俄罗斯苏维埃共和国'},
    4:  {'alignment': 'alliance',  'economy': 180000, 'name': '欧洲联合共和国'},
    5:  {'alignment': 'covenant',  'economy':  62000, 'name': '大日本帝国'},
    6:  {'alignment': 'alliance',  'economy':  34000, 'name': '大英帝国'},
    7:  {'alignment': 'neutral',   'economy':  38000, 'name': '印度共和国'},
    8:  {'alignment': 'neutral',   'economy':  22000, 'name': '巴西联邦共和国'},
    9:  {'alignment': 'alliance',  'economy':  18000, 'name': '澳大利亚联邦'},
    10: {'alignment': 'neutral',   'economy':   5000, 'name': '南非联邦'},
    11: {'alignment': 'neutral',   'economy':  35000, 'name': '阿拉伯联合共和国'},
    12: {'alignment': 'alliance',  'economy':  22000, 'name': '加拿大联邦'},
}
# 13-35 来自 COUNTRIES（card_pool.json 提供）
for cid, info in COUNTRIES.items():
    FULL_COUNTRY_DATA[cid] = {
        'alignment': info['alignment'],
        'economy': info['economy'],
        'name': info['name'],
    }
