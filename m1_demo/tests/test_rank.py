"""tests/test_rank.py — M1 规格：新兵 / 尉官 两档"""
from rank import apply_battle_result, get_rank_info, score_to_label


def test_newbie_win():
    score, deg = apply_battle_result(500, won=True)
    assert score == 520          # 新兵赢 +20
    assert deg is None


def test_newbie_lose():
    score, deg = apply_battle_result(500, won=False)
    assert score == 490          # 新兵输 -10


def test_officer_demotion_to_newbie():
    """尉官 1005 输 -11 = 994 < 1000 → 降级新兵"""
    score, deg = apply_battle_result(1005, won=False)
    assert score == 994
    assert deg == "降级为新兵"


def test_officer_no_demotion():
    """尉官 1011 输 -11 = 1000，仍 ≥1000 不降级"""
    score, deg = apply_battle_result(1011, won=False)
    assert score == 1000
    assert deg is None


def test_min_score_is_zero():
    score, _ = apply_battle_result(5, won=False)
    assert score == 0


def test_newbie_no_negative():
    score, _ = apply_battle_result(3, won=False)
    assert score == 0


def test_rank_labels():
    assert score_to_label(0) == "新兵"
    assert score_to_label(999) == "新兵"
    assert score_to_label(1000) == "尉官"
    assert score_to_label(1500) == "尉官"
    # 超出上限按最高段位
    assert score_to_label(5000) == "尉官"


def test_get_rank_info():
    info = get_rank_info(1500)
    assert info.label == "尉官"
    assert info.win_pts == 22
    assert info.lose_pts == 11
    assert info.next_threshold is None


def test_officer_promotion():
    """新兵 980 赢 +20 = 1000 → 跨入尉官"""
    score, msg = apply_battle_result(980, won=True)
    assert score == 1000
    assert score_to_label(score) == "尉官"


def test_win_score_caps_at_top_rank():
    """最高段位仍按尉官 +22 结算（不引入 M2+ 段位）"""
    score, _ = apply_battle_result(5000, won=True)
    assert score == 5022
