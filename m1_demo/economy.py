"""
economy.py — 经济校验（前端辅助层）
"""

BALANCE_HARD_CAP = 9_999_999_999_999
BALANCE_SOFT_CAP = 1_000_000_000_000_000
TRANSACTION_MAX  = 999_999_999_999


def can_purchase(balance: int, amount: int) -> tuple[bool, int]:
    """
    预检购买请求，按优先级返回错误码。
    返回 (can_proceed, error_code)。code=0 表示可执行。
    """
    if amount <= 0:
        return False, 4000
    if amount > TRANSACTION_MAX:
        return False, 4003
    if balance < amount:
        return False, 4001
    if balance > BALANCE_HARD_CAP:
        return False, 4005
    return True, 0


def format_balance(n: int) -> str:
    if n >= 1_0000_0000:
        return f"{n / 1_0000_0000:.2f}亿"
    elif n >= 1_0000:
        return f"{n / 1_0000:.2f}万"
    else:
        return f"{n:,}"
