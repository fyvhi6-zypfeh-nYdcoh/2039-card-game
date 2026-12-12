# -*- coding: utf-8 -*-
"""
M4-A 卡池生成器：21 国 × 12 兵种 × L1-L8 全开常驻 = 2016 张
─────────────────────────────────────────────────────────────
决策 2（2026-09-05）：卡池全等级常驻，不做 tier 硬封顶。
- ATK = L×12, HP = L×8（固定公式，无随机，M1 验收通过）
- 掉落 vs 上场分离：卡包可掉 L8，上场需主站研发达标（M2.5 过滤）
- 每国每兵种每级 1 张（96 张/国 × 21 国 = 2016 张）
"""
from .countries import (
    COUNTRIES_21, CATEGORIES, CATEGORY_NAMES, MAIN_COUNTRY_IDS, VASSAL_OF,
)

# 兵种 Cost 修正（PLACEHOLDER，可后续 playtest 调整）
CATEGORY_COST_MOD = {
    "infantry": 0, "light_tank": 1, "medium_tank": 1, "heavy_tank": 1,
    "fighter": 2, "bomber": 2, "submarine": 1, "carrier": 1,
    "missile": 3, "aa_gun": 0, "at_gun": 0, "battleship": 1,
}


def generate_card_pool() -> list[dict]:
    """确定性生成 2016 张卡（21 国 × 12 兵种 × 8 级）"""
    pool = []
    for cid, name, cdir, alignment, is_main, vassal_of in COUNTRIES_21:
        for level in range(1, 9):
            for cat in CATEGORIES:
                pool.append({
                    "card_id": f"{cdir}_l{level}_{cat}",
                    "name": f"{name}·{CATEGORY_NAMES[cat]}-L{level}",
                    "country_id": cid,
                    "country_name": name,
                    "country_dir": cdir,
                    "alignment": alignment,
                    "level": level,
                    "category": cat,
                    "atk": level * 12,
                    "hp": level * 8,
                    "cost": level + CATEGORY_COST_MOD[cat],
                    "is_main_country": is_main,
                    "vassal_of": vassal_of,
                })
    return pool


# 模块加载时构建一次（2016 张，内存常驻）
CARD_POOL = generate_card_pool()


def build_index(pool: list[dict]) -> dict:
    """(country_id, level) -> list[card]，用于快速过滤"""
    idx = {}
    for c in pool:
        key = (c["country_id"], c["level"])
        idx.setdefault(key, []).append(c)
    return idx


CARD_INDEX = build_index(CARD_POOL)


if __name__ == "__main__":
    print("total cards:", len(CARD_POOL))
    by_country = {}
    for c in CARD_POOL:
        by_country[c["country_id"]] = by_country.get(c["country_id"], 0) + 1
    print("per-country:", dict(sorted(by_country.items())))
    assert len(CARD_POOL) == 2016, f"expect 2016, got {len(CARD_POOL)}"
    # 校验 ATK/HP 公式
    for c in CARD_POOL:
        assert c["atk"] == c["level"] * 12
        assert c["hp"] == c["level"] * 8
    print("[OK] 2016 张卡池校验通过")
