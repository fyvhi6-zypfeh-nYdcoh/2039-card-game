"""
mock_main_station.py — 模拟白迁主站（独立 Flask 服务）
端口：5000（默认）或命令行参数指定
"""

import sys
import sqlite3
import uuid
import time
from functools import wraps
from flask import Flask, request, jsonify, g

app = Flask(__name__)
DB_PATH = "mock_mainstation.db"


# ─── Database helpers ──────────────────────────────────────────────────────

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH, check_same_thread=False)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT    UNIQUE NOT NULL,
            token      TEXT    NOT NULL,
            balance    INTEGER NOT NULL DEFAULT 100_000_000_000,
            country_id INTEGER NOT NULL DEFAULT 13,
            country_name TEXT NOT NULL DEFAULT '白迁共制共和国',
            alignment  TEXT    NOT NULL DEFAULT 'covenant',
            tier       INTEGER NOT NULL DEFAULT 1,
            national_tech TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id   TEXT PRIMARY KEY,
            user_id    INTEGER NOT NULL,
            amount     INTEGER NOT NULL,
            purpose    TEXT,
            status     TEXT    NOT NULL DEFAULT 'pending',
            created_at TEXT    NOT NULL
        );
    """)

    # 确保测试用户存在
    cur = db.execute("SELECT user_id FROM users WHERE username = ?", ("test_user",))
    row = cur.fetchone()          # consume cursor
    if row is None:
        db.execute(
            "INSERT INTO users (username, token, balance) VALUES (?, ?, ?)",
            ("test_user", f"mock_token_{uuid.uuid4().hex[:12]}", 100_000_000_000),
        )
    db.commit()


# ─── Auth decorator ─────────────────────────────────────────────────────────

def require_auth(f):
    @wraps(f)
    def inner(*args, **kwargs):
        token = request.headers.get("Authorization", "")
        if not token.startswith("Bearer "):
            return jsonify({"error": "unauthorized"}), 401
        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE token = ?", (token[7:],)
        ).fetchone()
        if user is None:
            return jsonify({"error": "invalid token"}), 401
        g.user = dict(user)
        return f(*args, **kwargs)
    return inner


# ─── Routes ────────────────────────────────────────────────────────────────

@app.route("/api/auth/verify_token", methods=["POST"])
def verify_token():
    body = request.get_json() or {}
    username = body.get("username", "")
    db = get_db()
    user_row = db.execute(
        "SELECT user_id, token FROM users WHERE username = ?", (username,)
    ).fetchone()

    if user_row is None:
        token = f"mock_token_{uuid.uuid4().hex[:12]}"
        db.execute(
            "INSERT INTO users (username, token, balance) VALUES (?, ?, ?)",
            (username, token, 100_000_000_000),
        )
        db.commit()
        new_row = db.execute(
            "SELECT last_insert_rowid() as user_id"
        ).fetchone()
        return jsonify({"user_id": new_row["user_id"], "token": token})

    return jsonify({"user_id": user_row["user_id"], "token": user_row["token"]})


@app.route("/api/profile/game_data", methods=["GET"])
@require_auth
def game_data():
    u = g.user
    return jsonify({
        "country_id":    u["country_id"],
        "country_name":  u["country_name"],
        "alignment":     u["alignment"],
        "tier":          u["tier"],
        "national_tech": {
            "infantry": u["tier"],
            "armor":    max(1, u["tier"] - 1),
            "air":      max(1, u["tier"] - 2),
        },
    })


@app.route("/api/economy/balance", methods=["GET"])
@require_auth
def balance():
    u = g.user
    return jsonify({"balance": u["balance"]})


@app.route("/api/economy/deduct", methods=["POST"])
@require_auth
def deduct():
    body = request.get_json() or {}
    order_id = body.get("order_id", "")
    amount   = body.get("amount", 0)
    purpose  = body.get("purpose", "")

    if not order_id or amount <= 0:
        return jsonify({"error": "invalid params"}), 400

    db = get_db()

    # 幂等检查
    existing = db.execute(
        "SELECT status, amount FROM orders WHERE order_id = ? AND user_id = ?",
        (order_id, g.user["user_id"]),
    ).fetchone()

    if existing:
        user = db.execute(
            "SELECT balance FROM users WHERE user_id = ?", (g.user["user_id"],)
        ).fetchone()
        return jsonify({"success": True, "new_balance": user["balance"], "cached": True})

    if g.user["balance"] < amount:
        return jsonify({"success": False, "error": "insufficient balance"}), 400

    db.execute(
        "UPDATE users SET balance = balance - ? WHERE user_id = ?",
        (amount, g.user["user_id"]),
    )
    db.execute(
        "INSERT INTO orders (order_id, user_id, amount, purpose, status, created_at) "
        "VALUES (?, ?, ?, ?, 'completed', ?)",
        (order_id, g.user["user_id"], amount, purpose, time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    db.commit()
    new_balance = g.user["balance"] - amount
    return jsonify({"success": True, "new_balance": new_balance, "cached": False})


@app.route("/api/map/units", methods=["GET"])
def units():
    return jsonify({
        "units": [
            {"unit_id": "u01", "name": "第1集团军",   "tier": 3, "atk": 36, "hp": 24},
            {"unit_id": "u02", "name": "第2装甲师",   "tier": 4, "atk": 48, "hp": 32},
            {"unit_id": "u03", "name": "第3航空队",   "tier": 2, "atk": 24, "hp": 16},
            {"unit_id": "u04", "name": "第4潜艇支队", "tier": 5, "atk": 60, "hp": 40},
            {"unit_id": "u05", "name": "第5防空旅",   "tier": 3, "atk": 36, "hp": 24},
        ]
    })


# ─── Entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    with app.app_context():
        init_db()
    print(f"[Mock Main Station] Running on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
