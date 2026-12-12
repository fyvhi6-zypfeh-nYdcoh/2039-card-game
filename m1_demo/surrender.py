"""
surrender.py — 投降惩罚系统
"""


def get_surrender_multiplier(consecutive_surrenders: int) -> float:
    """
    连续投降次数 → 奖励倍率。
    0=1.0 | 1=0.9 | 2=0.7 | 3+=0.5 | 6+=0.0
    """
    if consecutive_surrenders >= 6:
        return 0.0
    if consecutive_surrenders >= 3:
        return 0.5
    if consecutive_surrenders >= 2:
        return 0.7
    if consecutive_surrenders >= 1:
        return 0.9
    return 1.0


def apply_surrender(base_reward: int, consecutive_surrenders: int) -> int:
    mult = get_surrender_multiplier(consecutive_surrenders)
    return int(base_reward * mult)
