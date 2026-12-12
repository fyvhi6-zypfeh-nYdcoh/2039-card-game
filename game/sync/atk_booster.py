"""
M2.5 战斗前增强：从 game_atk_multiplier 查兵种类倍率 → 修正 card.atk
────────────────────────────────────────────────────────────
不改动 battle_engine.resolve_battle 核心逻辑，
只在外层做 ATK 倍率注入。
"""
from ..db import get_game_db

# card.category → game_atk_multiplier column
CAT_TO_MUL_COL = {
    'infantry':    'infantry',
    'light_tank':  'tank',
    'medium_tank': 'tank',
    'heavy_tank':  'tank',
    'submarine':   'naval',
    'carrier':     'naval',
    'battleship':  'naval',
    'fighter':     'air',
    'bomber':      'air',
    'missile':     'missile',
    'aa_gun':      'aa',
    'at_gun':      'at',
}


def load_atk_multipliers(country_id: int) -> dict:
    """查预计算倍率表，返回 {infantry: 1.10, tank: 1.0, ...}"""
    conn = get_game_db()
    row = conn.execute(
        'SELECT * FROM game_atk_multiplier WHERE country_id=?',
        (country_id,)
    ).fetchone()
    conn.close()
    if row is None:
        return {k: 1.0 for k in CAT_TO_MUL_COL.values()}
    return {
        col: row[col]
        for col in ['infantry', 'tank', 'naval', 'air', 'missile', 'aa', 'at']
    }


def apply_card_atk(card, multipliers: dict) -> float:
    """
    单卡 ATK = base_atk × 兵种倍率（来自 tech_addons 加法叠加）
    注意：此倍率是 PvP 时双方的「兵种熟练度」，与 tech_mod（tier 差）是不同维度
    """
    col = CAT_TO_MUL_COL.get(card.category, 'general')
    mul = multipliers.get(col, 1.0)
    # 兼容 CardInstance + dict
    atk = getattr(card, 'atk', 0) if hasattr(card, 'atk') else card.get('atk', 0)
    return round(atk * mul, 1)


def apply_lanes(lanes: list[list], country_id: int) -> list[list]:
    """
    为 deck 中每张卡注入 ATK 倍率（返回新对象，不改原卡）
    新属性 card._effective_atk 供 resolve_battle 内部读取
    """
    muls = load_atk_multipliers(country_id)
    result = []
    for lane in lanes:
        new_lane = []
        for card in lane:
            eff = apply_card_atk(card, muls)
            # 创建副本注入 _effective_atk
            if hasattr(card, '_replace'):
                new_card = card._replace()
                new_card._effective_atk = eff
            else:
                # dict 路径
                new_card = dict(card)
                new_card['_effective_atk'] = eff
            new_lane.append(new_card)
        result.append(new_lane)
    return result
