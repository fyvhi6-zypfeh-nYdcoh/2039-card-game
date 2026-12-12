"""tests/test_card_generator.py"""
import re
from card_pool import generate_baqian_pool, draw_cards, apply_pity, CardInstance

CARDS = generate_baqian_pool(seed=42)


def test_atk_formula():
    """ATK = tech_level × 12（基础卡，不含强化型）"""
    for c in CARDS:
        if "强化型" not in c.name:
            assert c.atk == c.tech_level * 12, f"{c.card_id}: {c.atk} != {c.tech_level}*12"


def test_hp_formula():
    """HP = tech_level × 8（基础卡，不含强化型）"""
    for c in CARDS:
        if "强化型" not in c.name:
            assert c.hp == c.tech_level * 8, f"{c.card_id}: {c.hp} != {c.tech_level}*8"


def test_12_categories():
    import re
    cat_re = re.compile(r"baqian_l\d+_(.+)_\d{3}")
    cats = {cat_re.match(c.card_id).group(1) for c in CARDS}
    expected = {
        "infantry", "light_tank", "medium_tank", "heavy_tank",
        "fighter", "bomber", "submarine", "carrier",
        "missile", "aa_gun", "at_gun", "battleship",
    }
    assert expected.issubset(cats), f"Missing categories: {expected - cats}"


def test_pool_size():
    """L1-L8 × 12 兵种 = 96 基础卡 + 每级 1 强化型 = 192"""
    assert 190 <= len(CARDS) <= 200, f"Pool size {len(CARDS)}"


def test_card_id_format():
    for c in CARDS:
        assert re.match(r'baqian_l[1-8]_[a-z_]+_\d{3}', c.card_id), \
            f"Bad card_id: {c.card_id}"


def test_no_random_duplicates():
    """同 card_id 的 ATK/HP 完全一致（确定性）"""
    seen = {}
    for c in CARDS:
        if c.card_id in seen:
            assert seen[c.card_id].atk == c.atk
            assert seen[c.card_id].hp == c.hp
        seen[c.card_id] = c


def test_draw_cards_deterministic():
    a = draw_cards(CARDS, 5, seed=123)
    b = draw_cards(CARDS, 5, seed=123)
    assert [c.card_id for c in a] == [c.card_id for c in b]


def test_pity_counter():
    """pity=9（临界）→ 第 1 抽即触发保底（pity 到 10），抽非普通卡，pity 重置为 0；
    随后 4 抽正常递增，最终 pity = 4。"""
    pool = CARDS
    drawn, new_pity = apply_pity(pool, pity_counter=9, seed=99)
    assert new_pity == 4, f"pity should be 4, got {new_pity}"
    # 保底触发：首抽必为非普通（稀有+）卡
    assert drawn[0].rarity != "common", "pity pull should guarantee a rare+"
