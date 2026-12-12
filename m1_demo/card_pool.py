"""
card_pool.py — 白迁卡池生成器（L1-L8 全量）
规则：ATK = tech_level × 12，HP = tech_level × 8
强化型卡牌（+6 ATK / +4 HP）额外生成，不受此公式约束。
"""

import random
from dataclasses import dataclass
from typing import Optional

BASE_CATEGORIES = [
    "infantry", "light_tank", "medium_tank", "heavy_tank",
    "fighter", "bomber", "submarine", "carrier",
    "missile", "aa_gun", "at_gun", "battleship",
]

CATEGORY_NAMES = {
    "infantry":    "步兵",
    "light_tank":  "轻型坦克",
    "medium_tank": "中型坦克",
    "heavy_tank":  "重型坦克",
    "fighter":     "战斗机",
    "bomber":      "轰炸机",
    "submarine":   "潜艇",
    "carrier":     "航母",
    "missile":     "导弹",
    "aa_gun":      "防空炮",
    "at_gun":      "反坦克炮",
    "battleship":  "战列舰",
}

RARITY_WEIGHTS = {"common": 50, "uncommon": 30, "rare": 15, "epic": 4, "legendary": 1}

RARITY_NAMES = {
    "common":    "普通",
    "uncommon":  "稀有",
    "rare":      "卓越",
    "epic":      "史诗",
    "legendary": "传说",
}


@dataclass
class CardInstance:
    card_id: str
    name: str
    atk: int
    hp: int
    tech_level: int        # 1-8
    rarity: str
    ability: Optional[str]
    ability_param: Optional[int]


def generate_baqian_pool(seed: int = 42) -> list[CardInstance]:
    """
    L1-L8 × 12 兵种 = 96 基础卡。
    L1-L8 每级附加 1 张强化型，最终约 192 张。
    强化型不在 ATK=LV×12 / HP=LV×8 公式内（+6/+4）。
    """
    rng = random.Random(seed)
    pool: list[CardInstance] = []
    counter = {cat: 0 for cat in BASE_CATEGORIES}

    for tier in range(1, 9):
        for cat in BASE_CATEGORIES:
            counter[cat] += 1
            idx = counter[cat]

            rarity = rng.choices(
                list(RARITY_WEIGHTS.keys()),
                weights=list(RARITY_WEIGHTS.values()),
                k=1,
            )[0]

            atk = tier * 12
            hp  = tier * 8

            ability = None
            ability_param = None
            roll = rng.random()
            if roll < 0.02:
                ability = "direct_win"
                ability_param = 7
            elif roll < 0.06:
                ability = "aoe"
                ability_param = tier
            elif roll < 0.12:
                ability = "taunt"
                ability_param = 1
            elif roll < 0.18:
                ability = "shield"
                ability_param = tier * 5

            card_id = f"baqian_l{tier}_{cat}_{idx:03d}"
            name = f"{CATEGORY_NAMES[cat]}{RARITY_NAMES[rarity]}-{tier}级"

            pool.append(CardInstance(
                card_id=card_id, name=name, atk=atk, hp=hp,
                tech_level=tier, rarity=rarity,
                ability=ability, ability_param=ability_param,
            ))

            # 每级强化型各一张
            counter[cat] += 1
            idx2 = counter[cat]
            pool.append(CardInstance(
                card_id=f"baqian_l{tier}_{cat}_{idx2:03d}",
                name=f"{CATEGORY_NAMES[cat]}强化型{tier}级",
                atk=atk + 6, hp=hp + 4,
                tech_level=tier, rarity=rarity,
                ability=None, ability_param=None,
            ))

    return pool


def draw_cards(pool: list[CardInstance], count: int = 5,
               seed: int = None) -> list[CardInstance]:
    rng = random.Random(seed)
    return rng.sample(pool, k=min(count, len(pool)))


def apply_pity(pool: list[CardInstance], pity_counter: int,
               seed: int = None) -> tuple[list[CardInstance], int]:
    """
    保底：pity >= 10 时强制抽稀有+。
    返回 (抽到的牌, 新 pity_counter)。
    """
    rng = random.Random(seed)
    drawn: list[CardInstance] = []
    pity = pity_counter

    for _ in range(5):
        pity += 1
        if pity >= 10:
            candidates = [c for c in pool if c.rarity != "common"]
            if not candidates:
                candidates = pool
            drawn.append(rng.choice(candidates))
            pity = 0
        else:
            drawn.append(rng.choice(pool))

    return drawn, pity
