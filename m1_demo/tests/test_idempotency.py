# -*- coding: utf-8 -*-
"""④ 主站扣款幂等压测 100 次（M1 第四章 checklist）

mock_main_station.deduct 以 order_id 做幂等键：
  同一 order_id 重复提交 → 仅首次扣款，后续返回 cached=True，余额不变。
压测 100 次重复提交同一订单，验证最终只扣一次。
"""

import os
import sys
import tempfile

import pytest

# 注入 flask 替身（无真实 Flask 环境时），保留 mock_main_station 的 route 逻辑
import tests._flask_stub as _stub  # noqa: F401
sys.modules.setdefault("flask", _stub)

import mock_main_station as mms


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "mock_mainstation.db"
    monkeypatch.setattr(mms, "DB_PATH", str(db))
    with mms.app.app_context():
        mms.init_db()
    mms.app.config["TESTING"] = True
    return mms.app.test_client()


def _get_token(client):
    r = client.post("/api/auth/verify_token", json={"username": "stress_user"})
    return r.get_json()["token"]


def test_repeat_same_order_100_times_deducts_once(client):
    """同一 order_id 提交 100 次 → 仅扣款 1 次，最终余额 = 初始 - 50万"""
    token = _get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    amount = 500_000
    order_id = "ord_stress_001"

    balances = []
    cached_count = 0
    for _ in range(100):
        r = client.post(
            "/api/economy/deduct",
            json={"order_id": order_id, "amount": amount, "purpose": "test"},
            headers=headers,
        )
        assert r.status_code == 200
        body = r.get_json()
        assert body["success"] is True
        if body.get("cached"):
            cached_count += 1
        balances.append(body["new_balance"])

    # 第 1 次实扣，后 99 次命中缓存
    assert cached_count == 99
    # 余额稳定：只有一次扣款
    assert balances[0] == 100_000_000_000 - amount
    assert balances[-1] == 100_000_000_000 - amount
    assert len(set(balances)) == 1


def test_different_orders_each_deduct(client):
    """100 个不同 order_id → 各扣一次（共扣 100 × 50万）"""
    token = _get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    amount = 500_000
    start = 100_000_000_000
    for i in range(100):
        r = client.post(
            "/api/economy/deduct",
            json={"order_id": f"ord_distinct_{i}", "amount": amount, "purpose": "test"},
            headers=headers,
        )
        assert r.get_json()["success"] is True
    final = client.get("/api/economy/balance", headers=headers).get_json()["balance"]
    assert final == start - 100 * amount


def test_invalid_order_rejected(client):
    """参数缺失/金额为 0 → 400，不扣款"""
    token = _get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    r1 = client.post("/api/economy/deduct", json={"order_id": "", "amount": 500_000}, headers=headers)
    r2 = client.post("/api/economy/deduct", json={"order_id": "x", "amount": 0}, headers=headers)
    assert r1.status_code == 400
    assert r2.status_code == 400
    bal = client.get("/api/economy/balance", headers=headers).get_json()["balance"]
    assert bal == 100_000_000_000
