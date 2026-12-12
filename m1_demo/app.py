"""
app.py — M1 Flask Demo（5001端口）
单页 Jinja2 模板 + 原生 JS，无 WebSocket/SocketIO。
"""

import os
import sqlite3
import time
import uuid
from pathlib import Path

from flask import Flask, render_template, request, redirect, url_for, session, jsonify

# ─── Resolve mock main station URL ───────────────────────────────────────

MOCK_HOST = os.environ.get("MOCK_MAIN_HOST", "http://localhost:5000")

# ─── Flask setup ─────────────────────────────────────────────────────────

import traceback as _tb

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "m1_demo_secret_key_2039")
BASE_DIR = Path(__file__).parent.resolve()
DB_PATH  = BASE_DIR / "m1_demo.db"

# ─── Global error handler →写入文件日志───
@app.errorhandler(Exception)
def _handle(err):
    try:
        with open(BASE_DIR / "_app_errors.log", "a", encoding="utf-8") as f:
            f.write(f"\n{'='*60}\n")
            f.write(f"TS: {time.strftime('%H:%M:%S')}\n")
            f.write(_tb.format_exc())
    except Exception:
        pass
    # 返回纯文本，避免 render_template 再次抛异常
    return f"Internal Server Error: {err}", 500

# ─── Custom Jinja filter ────────────────────────────────────────────────

@app.template_filter("fmt")
def fmt_number(n):
    """Format large number to Chinese-friendly string"""
    if n is None:
        return "0"
    n = int(n)
    if n >= 1_0000_0000:
        return f"{n / 1_0000_0000:.2f}亿"
    elif n >= 1_0000:
        return f"{n / 1_0000:.2f}万"
    else:
        return f"{n:,}"

# ─── DB helpers ─────────────────────────────────────────────────────────

def get_db():
    db = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS players (
            user_id   INTEGER PRIMARY KEY,
            username  TEXT UNIQUE NOT NULL,
            token     TEXT    NOT NULL,
            balance   INTEGER NOT NULL DEFAULT 100000000000,
            cards     TEXT    NOT NULL DEFAULT '[]',
            deck      TEXT    NOT NULL DEFAULT '[]',
            rank_score INTEGER NOT NULL DEFAULT 500,
            consecutive_surrenders INTEGER NOT NULL DEFAULT 0,
            battle_count INTEGER NOT NULL DEFAULT 0,
            pity_counter INTEGER NOT NULL DEFAULT 0,
            task_state TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS battle_log (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id   INTEGER NOT NULL,
            won       INTEGER NOT NULL,
            rank_delta INTEGER NOT NULL,
            reward    INTEGER NOT NULL,
            ts        TEXT    NOT NULL
        );
    """)
    db.commit()

# ─── Imports ─────────────────────────────────────────────────────────────

import sys
sys.path.insert(0, str(BASE_DIR))
from card_pool import generate_baqian_pool, apply_pity, CardInstance
from battle_engine import resolve_battle, simulate_opponent_deck, NUM_LANES
from rank import apply_battle_result, get_rank_info
from economy import format_balance
from surrender import apply_surrender
from tasks import init_tasks, trigger_event, claim_reward, TaskState

# ─── M2.5 主站同步蓝图 ──────────────────────────────────────
sys.path.insert(0, str(BASE_DIR.parent))
from game.sync.routes import sync_bp
app.register_blueprint(sync_bp)

# ─── M3-D 匹配/段位/排行榜蓝图 ───────────────────────────────
from game.match.routes import match_bp
app.register_blueprint(match_bp)

# ─── M4-A 卡包分级蓝图 ───────────────────────────────────────
from game.pack.pack_routes import pack_bp
app.register_blueprint(pack_bp)

ALL_CARDS = generate_baqian_pool(seed=42)
CARD_MAP  = {c.card_id: c for c in ALL_CARDS}

# ─── Helpers ────────────────────────────────────────────────────────────

def card_to_dict(c: CardInstance) -> dict:
    return {
        "card_id":    c.card_id,
        "name":       c.name,
        "atk":        c.atk,
        "hp":         c.hp,
        "tech_level": c.tech_level,
        "rarity":     c.rarity,
        "ability":    c.ability,
        "cost":       min(c.tech_level + 1, 10),
    }

def cards_to_dicts(cards):
    return [card_to_dict(c) for c in cards]

def _safe_mock_get(path: str, token: str = ""):
    """Demo-safe: timeout=1s, never blocks."""
    import requests
    try:
        r = requests.get(
            f"{MOCK_HOST}{path}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=1,
        )
        if r.ok:
            return r.json()
    except Exception:
        pass
    return None

def _safe_mock_post(path: str, token: str, payload: dict):
    """Demo-safe: timeout=1s, never blocks."""
    import requests
    try:
        r = requests.post(
            f"{MOCK_HOST}{path}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload,
            timeout=1,
        )
        if r.ok:
            return r.json()
    except Exception:
        pass
    return None

def sync_player_balance(user_id: int, token: str):
    data = _safe_mock_get("/api/economy/balance", token)
    if data is not None:
        balance = data.get("balance", 0)
        db = get_db()
        db.execute("UPDATE players SET balance = ? WHERE user_id = ?", (balance, user_id))
        db.commit()
        return balance
    db = get_db()
    row = db.execute("SELECT balance FROM players WHERE user_id = ?", (user_id,)).fetchone()
    return row["balance"] if row else 0

def deduct_on_mock(token: str, order_id: str, amount: int, purpose: str):
    data = _safe_mock_post("/api/economy/deduct", token,
                           {"order_id": order_id, "amount": amount, "purpose": purpose})
    if data is not None:
        return data.get("success", False), data.get("new_balance", 0)
    return False, 0

# ─── Routes ─────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """M4 SPA 入口 — Vue Router 接管前端路由"""
    return flask.send_from_directory(str(CLIENT_DIR), 'index.html')

    cards_json = json.loads(player["cards"] or "[]")
    deck_json  = json.loads(player["deck"]  or "[]")
    task_state_json = json.loads(player["task_state"] or "{}")

    my_cards    = [CARD_MAP[cid] for cid in cards_json if cid in CARD_MAP]
    deck_cards  = [CARD_MAP[cid] for cid in deck_json  if cid in CARD_MAP]
    rank_info   = get_rank_info(player["rank_score"])
    balance_fmt = format_balance(player["balance"])

    default_tasks = init_tasks().tasks

    return render_template("index.html",
        step=step,
        user_id=user_id,
        username=player["username"],
        balance=balance_fmt,
        balance_raw=player["balance"],
        rank_score=player["rank_score"],
        rank_label=rank_info.label,
        my_cards=cards_to_dicts(my_cards),
        deck_cards=cards_to_dicts(deck_cards),
        deck_size=len(deck_cards),
        task_state=task_state_json,
        default_tasks=default_tasks,
        battle_count=player["battle_count"],
    )


@app.route("/login", methods=["POST"])
def login():
    username = (request.form.get("username") or "").strip()
    if not username:
        return redirect(url_for("index", step="home"))

    # M2.5 自给自足：游戏端自签 JWT（不再依赖主站签发）
    from game.sync.sync_profile import issue_token, register_local_user, DEFAULT_COUNTRY_ID
    # user_id 由 username 决定，确保同一用户名固定映射到同一 user_id
    user_id = abs(hash(username)) % 1_000_000
    token = issue_token(user_id, username, role="User", country_id=DEFAULT_COUNTRY_ID)

    db = get_db()
    existing = db.execute("SELECT user_id FROM players WHERE user_id = ?", (user_id,)).fetchone()
    if not existing:
        db.execute(
            "INSERT INTO players (user_id, username, token, balance) VALUES (?, ?, ?, ?)",
            (user_id, username, token, 100_000_000_000),
        )
        db.commit()
        _trigger_task(user_id, "login", {})
    else:
        db.execute("UPDATE players SET username = ?, token = ? WHERE user_id = ?",
                   (username, token, user_id))
        db.commit()

    session["user_id"] = user_id
    session["token"]   = token

    # 注册游戏端本地档案（M2.5 自给自足身份源，主站不可用时兜底）
    try:
        register_local_user(user_id, user_code=f"U{user_id}", nickname=username,
                            country_id=DEFAULT_COUNTRY_ID)
    except Exception:
        pass

    return redirect(url_for("index", step="sync"))


@app.route("/sync")
def sync():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("index", step="home"))

    db = get_db()
    player = db.execute("SELECT * FROM players WHERE user_id = ?", (user_id,)).fetchone()
    if not player:
        return redirect(url_for("index", step="home"))

    balance = sync_player_balance(user_id, session.get("token", ""))

    # M2.5: 尝试真实主站同步 → 获取 country_id/tier/ATK 倍率
    country_name = "白迁共制共和国"
    country_tier = 1
    country_id   = 0
    sync_ok = False
    try:
        from game.sync.sync_profile import do_sync
        sync_result = do_sync(session.get("token", ""))
        country_id   = sync_result.get("country_id", 0)
        country_name = sync_result.get("country_name", country_name)
        country_tier = sync_result.get("tier", country_tier)
        sync_ok = True
    except Exception:
        gd = _safe_mock_get("/api/profile/game_data", session.get("token", ""))
        if gd:
            country_name = gd.get("country_name", country_name)
            country_tier = gd.get("tier", country_tier)
    session["country_id"] = country_id

    rank_info = get_rank_info(player["rank_score"])
    return render_template("index.html",
        step="sync",
        user_id=user_id,
        username=player["username"],
        balance=format_balance(balance),
        balance_raw=balance,
        rank_score=player["rank_score"],
        rank_label=rank_info.label,
        country_name=country_name,
        country_tier=country_tier,
        country_id=country_id,
        sync_ok=sync_ok,
        default_tasks=init_tasks().tasks,
    )


@app.route("/buy_pack", methods=["POST"])
def buy_pack():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "not logged in"}), 401

    pack_type = request.form.get("pack_type", "")
    prices = {"L1_REC": 500_000, "L2_BASIC": 800_000}
    price = prices.get(pack_type, 0)

    if price <= 0:
        return redirect(url_for("index", step="packs"))

    db = get_db()
    player = db.execute("SELECT * FROM players WHERE user_id = ?", (user_id,)).fetchone()
    if not player:
        return redirect(url_for("index", step="home"))

    current_balance = player["balance"]
    if current_balance < price:
        return render_template("index.html",
            step="packs",
            error="余额不足，购买失败",
            user_id=user_id,
            drawn_cards=[],
            default_tasks=init_tasks().tasks,
        )

    # Demo 模式：本地直接扣款（不依赖 mock 主站）
    new_balance = current_balance - price

    pity = player["pity_counter"] or 0
    drawn, new_pity = apply_pity(ALL_CARDS, pity, seed=int(time.time()) % 10000)
    new_card_ids = [c.card_id for c in drawn]

    import json
    old_cards = json.loads(player["cards"] or "[]")
    new_cards = old_cards + new_card_ids

    db.execute(
        "UPDATE players SET cards = ?, balance = ?, pity_counter = ? WHERE user_id = ?",
        (json.dumps(new_cards), new_balance, new_pity, user_id),
    )
    db.commit()
    _trigger_task(user_id, "battle_complete", {})

    return render_template("index.html",
        step="packs",
        user_id=user_id,
        drawn_cards=cards_to_dicts(drawn),
        new_balance=format_balance(new_balance),
        balance_raw=new_balance,
        default_tasks=init_tasks().tasks,
    )


@app.route("/update_deck", methods=["POST"])
def update_deck():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "not logged in"}), 401

    selected = request.form.getlist("deck_card")
    if len(selected) > 20:
        selected = selected[:20]

    import json
    db = get_db()
    db.execute("UPDATE players SET deck = ? WHERE user_id = ?",
               (json.dumps(selected), user_id))
    db.commit()
    return redirect(url_for("index", step="decks"))


@app.route("/start_battle", methods=["POST"])
def start_battle():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("index", step="home"))

    import json
    db = get_db()
    player = db.execute("SELECT * FROM players WHERE user_id = ?", (user_id,)).fetchone()
    deck_ids = json.loads(player["deck"] or "[]")

    if not deck_ids:
        return redirect(url_for("index", step="decks"))

    deck_cards = [CARD_MAP[cid] for cid in deck_ids if cid in CARD_MAP]

    # 分配到 5 车道（取前 5 张，每张占一道）
    simple_lanes = [[] for _ in range(NUM_LANES)]
    for i, cid in enumerate(deck_ids[:NUM_LANES]):
        card = CARD_MAP.get(cid)
        if card:
            simple_lanes[i].append(card)

    opponent_lanes = simulate_opponent_deck(ALL_CARDS, country_tier=1, seed=int(time.time()))

    session["battle_lanes"] = [[card_to_dict(c) for c in lane] for lane in simple_lanes]
    session["opp_lanes"]    = [[card_to_dict(c) for c in lane] for lane in opponent_lanes[:NUM_LANES]]
    session["battle_step"]  = 0
    session["battle_done"]  = False

    return redirect(url_for("index", step="battle"))


@app.route("/play_round", methods=["POST"])
def play_round():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("index", step="home"))

    step = session.get("battle_step", 0)
    session["battle_step"] = step + 1

    if step >= 3:
        return _resolve_battle_end(user_id)

    # 回合 ATK 加成（简化）
    lanes = session.get("battle_lanes", [])
    opp   = session.get("opp_lanes", [])
    for lane in lanes:
        for card in lane:
            card["atk_current"] = card["atk"] + step * 5
    for lane in opp:
        for card in lane:
            card["atk_current"] = card["atk"] + step * 3

    return render_template("index.html",
        step="battle",
        user_id=user_id,
        battle_lanes=lanes,
        opp_lanes=opp,
        battle_step=step + 1,
        default_tasks=init_tasks().tasks,
    )


@app.route("/surrender", methods=["POST"])
def surrender():
    user_id = session.get("user_id")
    return _resolve_battle_end(user_id, surrender=True)


def _resolve_battle_end(user_id: int, surrender: bool = False):
    import json
    db = get_db()
    player = db.execute("SELECT * FROM players WHERE user_id = ?", (user_id,)).fetchone()

    won        = not surrender
    old_score  = player["rank_score"]
    consecutive = player["consecutive_surrenders"]
    if surrender:
        consecutive += 1
    else:
        consecutive = 0

    new_score, rank_msg = apply_battle_result(old_score, won)
    base_reward = 80_000 if won else 30_000
    reward     = apply_surrender(base_reward, consecutive)
    new_balance = player["balance"] + reward

    db.execute(
        "UPDATE players SET rank_score = ?, consecutive_surrenders = ?, "
        "balance = ?, battle_count = battle_count + 1 WHERE user_id = ?",
        (new_score, consecutive, new_balance, user_id),
    )
    db.execute(
        "INSERT INTO battle_log (user_id, won, rank_delta, reward, ts) VALUES (?, ?, ?, ?, ?)",
        (user_id, int(won), new_score - old_score, reward, time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    db.commit()

    _trigger_task(user_id, "battle_complete", {})
    if won:
        _trigger_task(user_id, "battle_win", {})

    lanes = session.get("battle_lanes", [])
    opp   = session.get("opp_lanes", [])

    lane_results = []
    p_wins = 0
    for i in range(NUM_LANES):
        p_atk = lanes[i][0]["atk"] if lanes and i < len(lanes) and lanes[i] else 0
        o_atk = opp[i][0]["atk"]   if opp   and i < len(opp)   and opp[i]   else 0
        pw    = p_atk >= o_atk
        if pw:
            p_wins += 1
        lane_results.append({
            "lane":       i + 1,
            "player_atk": p_atk,
            "opp_atk":    o_atk,
            "player_win": pw,
        })

    result = {
        "won":         won,
        "surrender":   surrender,
        "player_wins": p_wins,
        "opp_wins":    NUM_LANES - p_wins,
        "rank_msg":    rank_msg,
        "new_score":   new_score,
        "old_score":   old_score,
        "reward":      reward,
        "lane_results": lane_results,
    }

    return render_template("index.html",
        step="result",
        user_id=user_id,
        result=result,
        rank_info=get_rank_info(new_score),
        balance=format_balance(new_balance),
        balance_raw=new_balance,
        default_tasks=init_tasks().tasks,
    )


@app.route("/claim_task", methods=["POST"])
def claim_task():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("index", step="home"))

    task_id = request.form.get("task_id", "")
    db = get_db()
    player = db.execute("SELECT * FROM players WHERE user_id = ?", (user_id,)).fetchone()

    import json
    state = _dict_to_task_state(json.loads(player["task_state"] or "{}"))
    state, reward = claim_reward(state, task_id)
    new_balance = player["balance"] + reward

    db.execute(
        "UPDATE players SET balance = ?, task_state = ? WHERE user_id = ?",
        (new_balance, _task_state_to_dict(state), user_id),
    )
    db.commit()
    return redirect(url_for("index", step="tasks"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("index", step="home"))


# ─── Task helpers ────────────────────────────────────────────────────────

def _dict_to_task_state(d):
    from tasks import Task
    state = TaskState()
    default_state = init_tasks()
    for t in default_state.tasks:
        td = d.get(t.task_id, {})
        state.tasks.append(Task(
            task_id=t.task_id,
            description=t.description,
            condition=t.condition,
            target=t.target,
            reward=t.reward,
            completed=td.get("completed", False),
            rewarded=td.get("rewarded", False),
        ))
        state.progress[t.task_id] = td.get("progress", 0)
    return state

def _task_state_to_dict(state: TaskState) -> str:
    import json
    d = {}
    for t in state.tasks:
        d[t.task_id] = {
            "completed": t.completed,
            "rewarded":  t.rewarded,
            "progress":  state.progress.get(t.task_id, 0),
        }
    return json.dumps(d)

def _trigger_task(user_id: int, event: str, meta: dict):
    import json
    db = get_db()
    player = db.execute("SELECT task_state FROM players WHERE user_id = ?", (user_id,)).fetchone()
    if not player:
        return
    state = _dict_to_task_state(json.loads(player["task_state"] or "{}"))
    state = trigger_event(state, event, meta)
    db.execute(
        "UPDATE players SET task_state = ? WHERE user_id = ?",
        (_task_state_to_dict(state), user_id),
    )
    db.commit()


# ─── REST API (JSON) ──────────────────────────────────────────────────────
# E2E / programmatic clients use Bearer-token auth (not Flask session cookies).
# Token → DB lookup → user_id. Battle state in _BATTLE_STATE dict.

# In-memory battle state keyed by user_id (safe for single-process demo)
_BATTLE_STATE = {}

def _get_user(token: str):
    """Look up player by token. Returns (user_id, username) or (None, None)."""
    if not token:
        return None, None
    db = get_db()
    row = db.execute("SELECT user_id, username FROM players WHERE token=?", (token,)).fetchone()
    return (row["user_id"], row["username"]) if row else (None, None)

@app.route("/api/login", methods=["POST"])
def api_login():
    """JSON login: {username} -> {token, user_id, username}"""
    import json as _json
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    if not username:
        return jsonify({"error": "username required"}), 400
    token   = f"local_{uuid.uuid4().hex[:12]}"
    user_id = abs(hash(username)) % 1_000_000
    db = get_db()
    row = db.execute("SELECT user_id FROM players WHERE user_id=?", (user_id,)).fetchone()
    if not row:
        db.execute("INSERT INTO players (user_id,username,token,balance) VALUES (?,?,?,?)",
                   (user_id, username, token, 100_000_000_000))
        db.commit()
        _trigger_task(user_id, "login", {})
    else:
        db.execute("UPDATE players SET username=?,token=? WHERE user_id=?",
                   (username, token, user_id))
        db.commit()
    return jsonify({"token": token, "user_id": user_id, "username": username})

@app.route("/api/cards", methods=["GET"])
def api_cards():
    """Return player's card pool as JSON list."""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    user_id, _ = _get_user(token)
    if not user_id:
        return jsonify({"error": "not logged in"}), 401
    db = get_db()
    player = db.execute("SELECT cards FROM players WHERE user_id=?", (user_id,)).fetchone()
    import json
    card_ids = json.loads(player["cards"] or "[]") if player else []
    cards = [card_to_dict(CARD_MAP[cid]) for cid in card_ids if cid in CARD_MAP]
    return jsonify({"cards": cards, "count": len(cards)})

@app.route("/api/deck", methods=["GET", "POST"])
def api_deck():
    """GET: current deck. POST: set deck from {deck: [card_ids]}"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    user_id, _ = _get_user(token)
    if not user_id:
        return jsonify({"error": "not logged in"}), 401
    import json
    db = get_db()
    if request.method == "GET":
        player = db.execute("SELECT deck FROM players WHERE user_id=?", (user_id,)).fetchone()
        deck_ids = json.loads(player["deck"] or "[]") if player else []
        return jsonify({"deck": deck_ids})
    else:
        data = request.get_json(silent=True) or {}
        deck_ids = list(data.get("deck", []))
        if len(deck_ids) > 20:
            deck_ids = deck_ids[:20]
        db.execute("UPDATE players SET deck=? WHERE user_id=?", (json.dumps(deck_ids), user_id))
        db.commit()
        return jsonify({"deck": deck_ids, "count": len(deck_ids)})

@app.route("/api/pack/buy", methods=["POST"])
def api_pack_buy():
    """Buy pack: {pack_type} -> {cards, new_balance}"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    user_id, _ = _get_user(token)
    if not user_id:
        return jsonify({"error": "not logged in"}), 401
    import json
    data = request.get_json(silent=True) or {}
    pack_type = data.get("pack_type", "L1_REC")
    prices = {"L1_REC": 500_000, "L2_BASIC": 800_000}
    price = prices.get(pack_type, 0)
    db = get_db()
    player = db.execute("SELECT * FROM players WHERE user_id=?", (user_id,)).fetchone()
    if not player or player["balance"] < price:
        return jsonify({"error": "balance insufficient"}), 400
    new_balance = player["balance"] - price
    card_ids = json.loads(player["cards"] or "[]")
    from card_pool import generate_baqian_pool
    pool = generate_baqian_pool(seed=int(time.time() * 1000) % 1000000)
    n = 5 if pack_type == "L1_REC" else 3
    drawn = pool[:n]
    drawn_ids = [c.card_id for c in drawn]
    card_ids += drawn_ids
    db.execute("UPDATE players SET cards=?,balance=? WHERE user_id=?",
               (json.dumps(card_ids), new_balance, user_id))
    db.commit()
    return jsonify({"cards": [card_to_dict(c) for c in drawn], "new_balance": new_balance})

@app.route("/api/battle/start", methods=["POST"])
def api_battle_start():
    """Start battle: returns {battle_id, opponent, my_hp, opp_hp, lanes}"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    user_id, _ = _get_user(token)
    if not user_id:
        return jsonify({"error": "not logged in"}), 401
    import json
    db = get_db()
    player = db.execute("SELECT * FROM players WHERE user_id=?", (user_id,)).fetchone()
    if not player:
        return jsonify({"error": "player not found"}), 404
    deck_ids = json.loads(player["deck"] or "[]")
    if len(deck_ids) < 5:
        return jsonify({"error": "deck too small (< 5 cards)"}), 400
    lanes = [[] for _ in range(NUM_LANES)]
    for i, cid in enumerate(deck_ids[:NUM_LANES]):
        if cid in CARD_MAP:
            lanes[i % NUM_LANES].append({"card_id": cid, "atk": CARD_MAP[cid].atk, "hp": CARD_MAP[cid].hp})
    opp_cards = sorted(CARD_MAP.values(), key=lambda c: c.atk, reverse=True)[:NUM_LANES]
    opp_lanes = [[{"card_id": c.card_id, "atk": c.atk, "hp": c.hp}] for c in opp_cards]
    opp_name = f"AI_{uuid.uuid4().hex[:6]}"
    my_hp = sum(CARD_MAP[cid].hp for cid in deck_ids[:NUM_LANES] if cid in CARD_MAP)
    opp_hp  = sum(c.hp for c in opp_cards)
    battle_id = uuid.uuid4().hex
    _BATTLE_STATE[user_id] = {
        "battle_id": battle_id, "step": 0,
        "my_hp": my_hp, "opp_hp": opp_hp,
        "lanes": lanes, "opp_lanes": opp_lanes,
        "opp_name": opp_name, "done": False,
    }
    return jsonify({
        "battle_id": battle_id, "opponent": {"name": opp_name},
        "my_hp": my_hp, "opp_hp": opp_hp, "lanes": lanes,
    })

@app.route("/api/battle/round", methods=["POST"])
def api_battle_round():
    """Play a round: {action} -> {my_hp, opp_hp, done}"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    user_id, _ = _get_user(token)
    if not user_id:
        return jsonify({"error": "not logged in"}), 401
    state = _BATTLE_STATE.get(user_id)
    if not state:
        return jsonify({"error": "no active battle"}), 400
    data = request.get_json(silent=True) or {}
    action = data.get("action", "attack")
    if action == "surrender":
        state["done"] = True
        _resolve_battle_end(user_id, surrender=True)
        return jsonify({"my_hp": state["my_hp"], "opp_hp": state["opp_hp"], "done": True, "surrender": True})
    step = state["step"]
    state["step"] = step + 1
    for lane in state["lanes"]:
        for card in lane:
            card["atk_current"] = card["atk"] + step * 5
    for lane in state["opp_lanes"]:
        for c in lane:
            c["atk_current"] = c["atk"] + step * 5
    my_atk  = sum(max(0, c.get("atk_current", 0)) for lane in state["lanes"]      for c in lane)
    opp_atk = sum(max(0, c.get("atk_current", 0)) for lane in state["opp_lanes"] for c in lane)
    my_hp  = max(0, state["my_hp"]  - opp_atk)
    opp_hp = max(0, state["opp_hp"] - my_atk)
    state["my_hp"]  = my_hp
    state["opp_hp"] = opp_hp
    done = my_hp <= 0 or opp_hp <= 0 or step >= 2
    if done:
        state["done"] = True
        _resolve_battle_end(user_id, surrender=False)
    return jsonify({"my_hp": my_hp, "opp_hp": opp_hp, "done": done, "step": step})

@app.route("/api/battle/result", methods=["GET"])
def api_battle_result():
    """Get most recent battle result from battle_log."""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    user_id, _ = _get_user(token)
    if not user_id:
        return jsonify({"error": "not logged in"}), 401
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    last = conn.execute(
        "SELECT won,rank_delta,reward FROM battle_log WHERE user_id=? ORDER BY id DESC LIMIT 1",
        (user_id,)).fetchone()
    conn.close()
    if last:
        return jsonify({"won": bool(last["won"]), "rank_delta": last["rank_delta"], "reward": last["reward"]})
    return jsonify({"error": "no battle result"}), 404

# ─── Bootstrap ───────────────────────────────────────────────────────────

with app.app_context():
    init_db()

# M2.5 自给自足：初始化游戏端 DB（game.db），使同步/匹配/开包表在启动时即可用
try:
    from game.db import init_db as init_game_db
    init_game_db()
    print("[M2.5] game.db initialized (self-sufficient mode)")
except Exception as _e:
    print(f"[M2.5] game.db init skipped: {_e}")

# ─── M4 前端 SPA 托管 ────────────────────────────────────────────────
import flask
CLIENT_DIR = BASE_DIR.parent / "client" / "dist"

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_spa(path):
    """Vite build → Flask 静态托管，非 /api 非文件走 index.html"""
    if path.startswith('api/') or path.startswith('static/'):
        return flask.abort(404)
    resolved = CLIENT_DIR / path
    if path and resolved.is_file():
        return flask.send_from_directory(CLIENT_DIR, path)
    index = CLIENT_DIR / 'index.html'
    if not index.is_file():
        return flask.Response(
            '<h2>前端尚未构建</h2>'
            '<p><code>client/dist</code> 不存在。请在 <code>client/</code> 下执行 '
            '<code>npm install &amp;&amp; npm run build</code> 后刷新。</p>'
            '<p>后端 API 仍可直接调用，例如 <code>/api/pack/tiers</code>。</p>',
            status=503, mimetype='text/html')
    return flask.send_from_directory(str(CLIENT_DIR), 'index.html')

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    print(f"[M1 Demo] Running on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
