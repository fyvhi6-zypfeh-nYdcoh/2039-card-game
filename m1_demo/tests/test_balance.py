"""tests/test_balance.py"""
from economy import can_purchase, BALANCE_HARD_CAP, BALANCE_SOFT_CAP, TRANSACTION_MAX


def test_normal_purchase():
    can, code = can_purchase(1_000_000_000_000, 500_000)
    assert can is True
    assert code == 0


def test_insufficient_balance():
    can, code = can_purchase(100_000, 500_000)
    assert can is False
    assert code == 4001


def test_over_cap():
    """balance > HARD_CAP 时拒绝"""
    can, code = can_purchase(BALANCE_HARD_CAP + 1, 500_000)
    assert can is False
    assert code == 4005


def test_single_tx_max():
    can, code = can_purchase(1_000_000_000_000, TRANSACTION_MAX + 1)
    assert can is False
    assert code == 4003


def test_zero_amount():
    can, code = can_purchase(100_000, 0)
    assert can is False
    assert code == 4000


def test_negative_amount():
    can, code = can_purchase(100_000, -1)
    assert can is False
    assert code == 4000


def test_exact_balance():
    """刚好够买"""
    can, code = can_purchase(500_000, 500_000)
    assert can is True
    assert code == 0


def test_soft_cap_not_blocking():
    """余额在硬上限之内时允许交易"""
    can, code = can_purchase(BALANCE_HARD_CAP, 1)
    assert can is True
    assert code == 0
