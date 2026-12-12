"""tests/test_battle.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from card_pool import generate_baqian_pool, CardInstance
from battle_engine import resolve_battle, get_tech_mod, simulate_opponent_deck, NUM_LANES

CARDS = generate_baqian_pool(seed=42)


def test_tech_mod_t1v4():
    """T1 vs T4: atk_mod≈1.40"""
    atk_m, hp_m = get_tech_mod(1, 4)
    assert abs(atk_m - 1.40) < 0.01, f"ATK mod={atk_m}"
    # HP mod = max(0.6, 1.0 + 3*0.05) = 1.15
    assert abs(hp_m - 1.15) < 0.01, f"HP mod={hp_m}"


def test_tech_mod_equal():
    atk_m, hp_m = get_tech_mod(3, 3)
    assert abs(atk_m - 1.0) < 0.001
    assert abs(hp_m  - 1.0) < 0.001


def test_5_lanes_win():
    p_cards = [[CardInstance("c1", "c1", 50, 40, 5, "common", None, None)] for _ in range(5)]
    o_cards = [[CardInstance("c2", "c2", 30, 30, 4, "common", None, None)] for _ in range(5)]
    result = resolve_battle(p_cards, o_cards, 1, 1)
    assert result.player_wins >= 3
    assert result.winner in ("player", "opponent")


def test_nuclear_wins():
    nuke = CardInstance("nuke", "核打击", 100, 80, 8, "common", "direct_win", 7)
    result = resolve_battle([[nuke]], [[]], 1, 1, nuclear_card_used=True)
    assert result.winner == "player"
    assert result.win_type == "nuclear"


def test_lanes_5():
    assert NUM_LANES == 5


def test_simulate_opponent():
    lanes = simulate_opponent_deck(CARDS, country_tier=1, seed=42)
    assert len(lanes) == 5
    assert all(isinstance(l, list) for l in lanes)


def test_stat_advantage_wins():
    # 逐卡击破模型：二级 tier 差 + 数值优势方确定获胜
    p = [[CardInstance("p1", "p1", 60, 120, 3, "common", None, None)]]
    o = [[CardInstance("o1", "o1", 25,  50, 3, "common", None, None)]]
    result = resolve_battle(p, o, 1, 4, max_turns=6)
    assert result.winner == "player"


def test_mutual_destruction_is_fair_tie():
    # 完全对称互毁 → 平局随机判定（不得系统性偏向某一方）
    import random as _r
    wins = {"player": 0, "opponent": 0}
    for seed in range(200):
        _r.seed(seed)
        p = [[CardInstance("p1", "p1", 50, 60, 3, "common", None, None)]]
        o = [[CardInstance("o1", "o1", 50, 60, 3, "common", None, None)]]
        result = resolve_battle(p, o, 1, 1)
        wins[result.winner] += 1
    # 200 次重复，双方胜率均应在 30%-70% 区间（无系统偏向）
    assert 60 <= wins["player"] <= 140, wins


def test_empty_lane_vs_filled():
    p = [[CardInstance("p1", "p1", 40, 30, 2, "common", None, None)]] + [[] for _ in range(4)]
    o = [[] for _ in range(5)]
    result = resolve_battle(p, o, 1, 1)
    assert result.player_wins >= 1


def test_high_tier_modifier():
    atk_m, _ = get_tech_mod(4, 1)
    assert atk_m < 1.0   # T4 vs T1 → 我方削弱
    o_atk_m, _ = get_tech_mod(1, 4)
    assert o_atk_m > 1.0  # T1 vs T4 → 对方削弱
