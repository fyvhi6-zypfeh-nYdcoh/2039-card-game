# -*- coding: utf-8 -*-
"""
game 端经济模块：无黑元余额操作（game.db）
──────────────────────────────────────────
M4-A 卡包扣款前置。余额存 game_user_balance 表。
- 初始余额 1000 亿（与 M1 players.balance 默认一致）
- deduct_balance / get_balance / grant_balance
"""
from .db import get_game_db

INITIAL_BALANCE = 100_000_000_000


class InsufficientBalance(Exception):
    pass


def _ensure_row(conn, user_id: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO game_user_balance(user_id, balance) VALUES(?,?)",
        (user_id, INITIAL_BALANCE),
    )


def get_balance(user_id: int) -> int:
    conn = get_game_db()
    try:
        _ensure_row(conn, user_id)
        row = conn.execute(
            "SELECT balance FROM game_user_balance WHERE user_id=?", (user_id,)
        ).fetchone()
        return row["balance"]
    finally:
        conn.close()


def deduct_balance(user_id: int, amount: int) -> int:
    """扣款，返回新余额；余额不足抛 InsufficientBalance"""
    if amount <= 0:
        raise ValueError("amount must be positive")
    conn = get_game_db()
    try:
        _ensure_row(conn, user_id)
        row = conn.execute(
            "SELECT balance FROM game_user_balance WHERE user_id=?", (user_id,)
        ).fetchone()
        cur = row["balance"]
        if cur < amount:
            raise InsufficientBalance(f"balance {cur} < {amount}")
        new_balance = cur - amount
        conn.execute(
            "UPDATE game_user_balance SET balance=?, updated_at=datetime('now','+8 hours') "
            "WHERE user_id=?",
            (new_balance, user_id),
        )
        conn.commit()
        return new_balance
    finally:
        conn.close()


def grant_balance(user_id: int, amount: int) -> int:
    """入账（战斗奖励/任务/升段等），返回新余额"""
    conn = get_game_db()
    try:
        _ensure_row(conn, user_id)
        row = conn.execute(
            "SELECT balance FROM game_user_balance WHERE user_id=?", (user_id,)
        ).fetchone()
        new_balance = row["balance"] + amount
        conn.execute(
            "UPDATE game_user_balance SET balance=?, updated_at=datetime('now','+8 hours') "
            "WHERE user_id=?",
            (new_balance, user_id),
        )
        conn.commit()
        return new_balance
    finally:
        conn.close()
