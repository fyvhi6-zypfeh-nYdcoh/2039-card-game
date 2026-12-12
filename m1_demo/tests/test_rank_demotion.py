# -*- coding: utf-8 -*-
"""② 段位跨级降级（M1 第四章 checklist）

M1 为两档：新兵 [0,999] 胜+20/负-10；尉官 [1000,1999] 胜+22/负-11。
跨级降级：尉官扣分后 < 1000 → 降级新兵（msg="降级为新兵"，分数下限 0）。
"""

from rank import apply_battle_result, score_to_label


def test_officer_demotion_boundary_1000():
    """尉官 1000 输 -11 = 989 < 1000 → 降级新兵"""
    score, msg = apply_battle_result(1000, won=False)
    assert score == 989
    assert msg == "降级为新兵"
    assert score_to_label(score) == "新兵"


def test_officer_cross_tier_three_losses_chain():
    """尉官连续 3 次失败：每次跨级扣减正确，逐级掉落新兵段"""
    # 1015 → 1004（尉官 -11）→ 993（尉官 -11，跨级降级）
    score, msg1 = apply_battle_result(1015, won=False)
    assert score == 1004
    assert msg1 is None
    assert score_to_label(score) == "尉官"

    score, msg2 = apply_battle_result(score, won=False)
    assert score == 993
    assert msg2 == "降级为新兵"          # 跨入新兵
    assert score_to_label(score) == "新兵"

    # 新兵段按 -10 扣减
    score, msg3 = apply_battle_result(score, won=False)
    assert score == 983
    assert msg3 is None


def test_officer_to_newbie_single_step():
    """尉官 1005 输 → 994 直接降回新兵"""
    score, msg = apply_battle_result(1005, won=False)
    assert score == 994
    assert msg == "降级为新兵"


def test_no_demotion_at_threshold():
    """尉官 1011 输 -11 = 1000，仍 >= 1000 不降级"""
    score, msg = apply_battle_result(1011, won=False)
    assert score == 1000
    assert msg is None
    assert score_to_label(score) == "尉官"


def test_demotion_floor_zero():
    """新兵段分数不会低于 0"""
    score, msg = apply_battle_result(5, won=False)
    assert score == 0
    assert msg is None


def test_promotion_then_demotion_roundtrip():
    """新兵 980 升 1000 入尉官；再输回 989 降级新兵（跨级往返）"""
    score, _ = apply_battle_result(980, won=True)
    assert score == 1000
    assert score_to_label(score) == "尉官"
    score, msg = apply_battle_result(score, won=False)
    assert score == 989
    assert msg == "降级为新兵"
    assert score_to_label(score) == "新兵"
