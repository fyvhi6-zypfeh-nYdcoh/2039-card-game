"""tests/test_surrender.py"""
from surrender import get_surrender_multiplier, apply_surrender


def test_normal_no_surrender():
    assert get_surrender_multiplier(0) == 1.0
    assert apply_surrender(50_000, 0) == 50_000


def test_1_surrender():
    assert get_surrender_multiplier(1) == 0.9
    assert apply_surrender(50_000, 1) == 45_000


def test_2_surrenders():
    assert get_surrender_multiplier(2) == 0.7
    assert apply_surrender(50_000, 2) == 35_000


def test_3_surrenders_half():
    assert get_surrender_multiplier(3) == 0.5
    assert apply_surrender(50_000, 3) == 25_000


def test_5_surrenders_still_half():
    assert get_surrender_multiplier(5) == 0.5
    assert apply_surrender(50_000, 5) == 25_000


def test_6_surrenders_zero():
    assert get_surrender_multiplier(6) == 0.0
    assert apply_surrender(50_000, 6) == 0


def test_9_surrenders_zero():
    assert get_surrender_multiplier(9) == 0.0
    assert apply_surrender(50_000, 9) == 0
