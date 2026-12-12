# -*- coding: utf-8 -*-
"""
2039 卡牌游戏 v2 —— Web 服务端
启动： python v2_server.py   然后打开 http://127.0.0.1:5210/
"""

import hashlib
import json
import os
import random
import re
import sys
import time

from flask import Flask, jsonify, request, send_from_directory, Response

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from game.core import rules as R          # noqa: E402
from game.core import countries as C      # noqa: E402
from game.core import deck as D           # noqa: E402
from game.core import battle as B         # noqa: E402
from game.core import ai as AI            # noqa: E402
from game.core import progression as PG   # noqa: E402
from game.core import newbie as NB         # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "v2_web")
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)

app = Flask(__name__, static_folder=None)

POOL = D.load_pool()
BATTLES: dict = {}

# ------------------------------------------------------------------ 账号
ACCOUNTS_PATH = os.path.join(DATA, "accounts.json")
SESSION = {"user": None}
DEFAULT_PASSWORD = "2039"          # 预置账号「马蒂厄」的初始密码
STARTER_USER = "马蒂厄"


def _hash(pwd: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}::{pwd}".encode("utf-8")).hexdigest()


def _load_accounts() -> dict:
    if os.path.exists(ACCOUNTS_PATH):
        try:
            with open(ACCOUNTS_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def _save_accounts(acc: dict):
    with open(ACCOUNTS_PATH, "w", encoding="utf-8") as f:
        json.dump(acc, f, ensure_ascii=False, indent=1)


def profile_path(user: str) -> str:
    safe = re.sub(r"[^\w\u4e00-\u9fff-]", "_", user)
    return os.path.join(DATA, f"profile_{safe}.json")


def load_profile_of(user: str):
    return PG.load_profile(profile_path(user))


def save_profile_of(user: str, prof):
    PG.save_profile(prof, profile_path(user))


def grant_all_cards(prof, currency: int = None):
    """发放全部卡牌（按同名上限）+ 指定货币"""
    for cid, card in POOL.items():
        if card.get("kind") == R.KIND_HQ:
            continue
        prof.collection[cid] = R.max_copies(card["rarity"])
    if currency is not None:
        prof.currency = int(currency)
    return prof


def ensure_starter():
    """首次启动时创建预置账号「马蒂厄」：全卡 + 10000 万无黑币"""
    acc = _load_accounts()
    if STARTER_USER in acc:
        return
    salt = os.urandom(8).hex()
    acc[STARTER_USER] = {"salt": salt, "hash": _hash(DEFAULT_PASSWORD, salt),
                         "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    _save_accounts(acc)
    prof = load_profile_of(STARTER_USER)
    prof.user = STARTER_USER
    grant_all_cards(prof, currency=10000)
    # 预置全卡测试账号：跳过新手任务
    prof.newbie = {"step": 3, "progress": 0, "done": True, "claimed": "（全卡账号）"}
    save_profile_of(STARTER_USER, prof)


ensure_starter()
# 未登录时用一个空的临时存档（前端会强制先登录）
PROFILE = PG.Profile()
PROFILE.user = ""


def save():
    u = SESSION.get("user")
    if u:
        save_profile_of(u, PROFILE)


# ------------------------------------------------------------------ 静态
@app.route("/")
def index():
    return send_from_directory(WEB, "index.html")


@app.route("/<path:p>")
def static_files(p):
    if os.path.exists(os.path.join(WEB, p)):
        return send_from_directory(WEB, p)
    return "not found", 404


# ------------------------------------------------------------------ 登录 / 注册
@app.post("/api/auth/register")
def auth_register():
    d = request.get_json(force=True) or {}
    user = str(d.get("user", "")).strip()
    pwd = str(d.get("pwd", ""))
    if len(user) < 2 or len(user) > 16:
        return jsonify({"ok": False, "msg": "用户名需 2~16 个字符"}), 400
    if len(pwd) < 4:
        return jsonify({"ok": False, "msg": "密码至少 4 位"}), 400
    acc = _load_accounts()
    if user in acc:
        return jsonify({"ok": False, "msg": "该用户名已存在"}), 400
    salt = os.urandom(8).hex()
    acc[user] = {"salt": salt, "hash": _hash(pwd, salt),
                 "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    _save_accounts(acc)
    prof = load_profile_of(user)
    prof.user = user
    save_profile_of(user, prof)
    return jsonify({"ok": True, "user": user, "msg": "注册成功"})


@app.post("/api/auth/login")
def auth_login():
    global PROFILE
    d = request.get_json(force=True) or {}
    user = str(d.get("user", "")).strip()
    pwd = str(d.get("pwd", ""))
    acc = _load_accounts()
    rec = acc.get(user)
    if not rec:
        return jsonify({"ok": False, "msg": "用户不存在"}), 400
    if _hash(pwd, rec["salt"]) != rec["hash"]:
        return jsonify({"ok": False, "msg": "密码错误"}), 400
    SESSION["user"] = user
    PROFILE = load_profile_of(user)
    PROFILE.user = user
    return jsonify({"ok": True, "user": user,
                    "currency": PROFILE.currency,
                    "cards": len(PROFILE.collection)})


@app.get("/api/auth/me")
def auth_me():
    u = SESSION.get("user")
    return jsonify({"ok": bool(u), "user": u,
                    "accounts": sorted(_load_accounts().keys())})


@app.post("/api/auth/logout")
def auth_logout():
    global PROFILE
    save()
    SESSION["user"] = None
    PROFILE = PG.Profile()
    PROFILE.user = ""
    return jsonify({"ok": True})


# ------------------------------------------------------------------ 元数据
@app.get("/api/bootstrap")
def bootstrap():
    return jsonify({
        "rarities": [{"key": k, **v} for k, v in R.RARITY.items()],
        "weights": R.WEIGHTS,
        "unit_types": [{"key": k, **{kk: vv for kk, vv in v.items() if kk != "key"}}
                       for k, v in R.UNIT_TYPES.items()],
        "keywords": [{"key": k, **v} for k, v in R.KEYWORDS.items()],
        "abilities": [{"key": k, **v} for k, v in R.ABILITY_TERMS.items()],
        "fight_term": R.FIGHT_TERM,
        "target_term": R.TARGET_TERM,
        "inhibit_term": R.INHIBIT_TERM,
        "frontline_term": R.FRONTLINE_TERM,
        "retreat_term": R.RETREAT_TERM,
        "turn_timing": R.TURN_TIMING,
        "deck_rules": {
            "size": R.DECK_SIZE, "main_min": R.DECK_MAIN_MIN,
            "ally_max": R.DECK_ALLY_MAX,
            "other_nations": R.DECK_OTHER_NATIONS, "hq_defense": R.HQ_DEFENSE,
        },
        "research": {
            "thresholds": R.RESEARCH_THRESHOLDS,
            "rp_win": R.RP_WIN, "rp_loss": R.RP_LOSS,
            "rp_per_kill": R.RP_PER_KILL, "rp_per_hq_damage": R.RP_PER_HQ_DAMAGE,
        },
        "nations": [
            {"code": n["code"], "name": n["name"], "short": n["short"], "tier": n["tier"],
             "tier_name": R.TIER_NAME[n["tier"]], "style": n["style"], "color": n["color"],
             "kards": n.get("kards"),
             "cards": C.nation_card_count(n["tier"]),
             "rarity": C.nation_rarity_count(n["tier"]),
             "per_weight": {str(w): C.quota(n["tier"], w) for w in R.WEIGHTS}}
            for n in C.ALL_NATIONS],
        "pack": {
            "size": R.PACK_SIZE,
            "odds": {str(w): PG.PACK_ODDS[w] for w in R.WEIGHTS},
            "elite_pct": round(PG.PACK_ODDS[1.0]["elite"] * 100, 1),
            "pack_with_elite_pct": round(PG.pack_elite_expectation() * 100, 1),
            "pity": {"index": PG.PITY_INDEX + 1,
                     "rarities": [R.rarity_name(r) for r in PG.PITY_RARITIES]},
            "price": R.PACK_PRICE, "nation_price": R.PACK_NATION_PRICE,
            "scrap": R.SCRAP_VALUE, "craft": R.CRAFT_COST,
        },
        "currency_name": R.CURRENCY_NAME,
        "pool_size": len(POOL),
    })


@app.get("/api/cards")
def cards():
    q = request.args.get("q", "").strip()
    cid = request.args.get("id", "").strip()
    country = request.args.get("country", "")
    tier = request.args.get("tier", "")
    rarity = request.args.get("rarity", "")
    kind = request.args.get("kind", "")
    weight = request.args.get("weight", "")
    try:
        page = int(request.args.get("page", 1))
        size = int(request.args.get("size", 60))
    except ValueError:
        page, size = 1, 60

    def _wrap(c):
        return {**c, "rarity_name": R.rarity_name(c["rarity"]),
                "max_copies": R.max_copies(c["rarity"]),
                "owned": PROFILE.copies(c["id"])}

    # 按 id 精确查询（前端回填卡组详情用）
    if cid:
        c = POOL.get(cid)
        return jsonify({"total": 1 if c else 0, "page": 1, "size": 1,
                        "items": [_wrap(c)] if c else []})

    # 批量 id（卡组详情一次性回填，保留重复项便于计数）
    ids_param = request.args.get("ids", "").strip()
    if ids_param:
        lst = [x for x in ids_param.split(",") if x in POOL]
        return jsonify({"total": len(lst), "page": 1, "size": max(1, len(lst)),
                        "items": [_wrap(POOL[x]) for x in lst]})

    countries = [x for x in request.args.get("countries", "").split(",") if x]
    out = []
    for c in POOL.values():
        if c["kind"] == R.KIND_HQ and kind != "hq":
            continue
        if country and c["country"] != country:
            continue
        if countries and c["country"] not in countries:
            continue
        if tier and c["tier"] != tier:
            continue
        if rarity and c["rarity"] != rarity:
            continue
        if kind and c["kind"] != kind:
            continue
        if weight and abs(c["weight"] - float(weight)) > 0.01:
            continue
        if q and q not in c["name"] and q not in c.get("text", ""):
            continue
        out.append(c)
    out.sort(key=lambda c: (c["country"], c["weight"], -R.RARITY[c["rarity"]]["rank"], c["cost"]))
    total = len(out)
    start = (page - 1) * size
    return jsonify({
        "total": total, "page": page, "size": size,
        "items": [_wrap(c) for c in out[start:start + size]],
    })


# ------------------------------------------------------------------ 档案 / 卡包
@app.get("/api/collection")
def collection():
    """我的收藏：列出已持有的卡牌及每种持有数量（军械库用）"""
    q = request.args.get("q", "").strip()
    tier = request.args.get("tier", "")
    rarity = request.args.get("rarity", "")
    kind = request.args.get("kind", "")
    country = request.args.get("country", "")
    weight = request.args.get("weight", "")
    try:
        size = int(request.args.get("size", 200))
        page = int(request.args.get("page", 1))
    except ValueError:
        page, size = 1, 200

    items = []
    kinds = 0
    total_copies = 0
    for cid, n in PROFILE.collection.items():
        c = POOL.get(cid)
        if not c or n <= 0:
            continue
        if country and c["country"] != country:
            continue
        if tier and c["tier"] != tier:
            continue
        if rarity and c["rarity"] != rarity:
            continue
        if kind and c["kind"] != kind:
            continue
        if weight and abs(c["weight"] - float(weight)) > 0.01:
            continue
        if q and q not in c["name"] and q not in c.get("text", ""):
            continue
        kinds += 1
        total_copies += n
        items.append({**c, "copies": n,
                      "max_copies": R.max_copies(c["rarity"]),
                      "rarity_name": R.rarity_name(c["rarity"])})
    items.sort(key=lambda c: (c["country"], c["weight"],
                              -R.RARITY[c["rarity"]]["rank"], c["cost"]))
    total = len(items)
    start = (page - 1) * size
    return jsonify({
        "total": total, "page": page, "size": size,
        "kinds": kinds, "copies": total_copies,
        "items": items[start:start + size],
    })


@app.get("/api/profile")
def profile():
    return jsonify({
        **PROFILE.__dict__,
        "unlocked": {m["code"]: PROFILE.unlocked_weight(m["code"])
                     for m in C.nations_of(R.TIER_MAIN)},
        "progress": PG.collection_progress(PROFILE, POOL),
    })


@app.get("/api/newbie")
def newbie_status():
    """新手任务状态（3 天任务 + 6 套可选预设卡组）"""
    st = NB.status(PROFILE)
    # 预置全卡账号 / 已拥有大量卡的账号视为跳过新手任务
    if len(PROFILE.collection) >= len(POOL) - 1:
        st["done"] = True
        st["ready"] = False
        st["skipped"] = True
    return jsonify(st)


@app.post("/api/newbie/claim")
def newbie_claim():
    """领取一套预设卡组：获得卡组内所有卡，之后新手任务结束"""
    d = request.get_json(force=True) or {}
    res = NB.claim(PROFILE, str(d.get("key", "")), POOL)
    if res.get("ok"):
        save()
    return jsonify(res)


@app.post("/api/pack/open")
def pack_open():
    d = request.get_json(force=True) or {}
    weight = float(d.get("weight", 1.0))
    nation = d.get("nation") or None
    res = PG.open_pack(PROFILE, POOL, weight, nation)
    if res.get("ok"):
        NB.on_pack_open(PROFILE)      # 新手任务 Day3：开包
        save()
    return jsonify(res)


@app.post("/api/craft")
def craft():
    d = request.get_json(force=True) or {}
    ok, msg = PROFILE.craft(d.get("card_id", ""), POOL)
    if ok:
        save()
    return jsonify({"ok": ok, "msg": msg, "scrap": PROFILE.scrap})


@app.post("/api/disenchant")
def disenchant():
    d = request.get_json(force=True) or {}
    ok, msg = PROFILE.disenchant(d.get("card_id", ""), POOL)
    if ok:
        save()
    return jsonify({"ok": ok, "msg": msg, "scrap": PROFILE.scrap})


# ------------------------------------------------------------------ 卡组
@app.post("/api/deck/auto")
def deck_auto():
    d = request.get_json(force=True) or {}
    main = d.get("main")
    if main not in C.NATION_BY_CODE:
        return jsonify({"ok": False, "msg": "未知主国"}), 400
    deck = D.auto_build(main, POOL, d.get("allies") or [], d.get("minors") or [],
                        seed=random.randrange(10 ** 6))
    v = D.validate(deck, POOL)
    return jsonify({"ok": True, "deck": deck, "validate": v,
                    "cards": D.deck_to_cards(deck, POOL),
                    "summary": D.summarize(deck, POOL)})


@app.post("/api/deck/validate")
def deck_validate():
    d = request.get_json(force=True) or {}
    deck = {"hq": d.get("hq"), "main": d.get("main"), "cards": d.get("cards", [])}
    v = D.validate(deck, POOL)
    return jsonify({"ok": v["ok"], "validate": v, "summary": D.summarize(deck, POOL)})


# ------------------------------------------------------------------ 对战
def _mk_battle(deck_spec: dict, foe_spec: dict, seed=None):
    notes = []
    if deck_spec.get("cards"):
        # 开局兜底：金卡 1 / 银卡 2 …超限的复本一律裁掉，不让违规卡组上桌
        deck0, notes = D.sanitize(deck_spec, POOL)
        if notes:
            notes = list(dict.fromkeys(notes))
    else:
        deck0 = D.auto_build(
            deck_spec.get("main", "baqian"), POOL, deck_spec.get("allies") or [],
            deck_spec.get("minors") or [], seed=random.randrange(10 ** 6))
    if not deck0.get("hq"):
        deck0["hq"] = f"hq_{deck0['main']}"
    foe_main = foe_spec.get("main") or random.choice(
        [m["code"] for m in C.nations_of(R.TIER_MAIN)])
    deck1 = D.auto_build(foe_main, POOL, foe_spec.get("allies") or [],
                         foe_spec.get("minors") or [], seed=random.randrange(10 ** 6))
    return deck0, deck1, notes


@app.post("/api/battle/start")
def battle_start():
    d = request.get_json(force=True) or {}
    deck0, deck1, dnotes = _mk_battle(d.get("deck") or {}, d.get("foe") or {})
    bid = f"b{len(BATTLES) + 1}_{random.randrange(1000, 9999)}"
    b = B.Battle(deck0, deck1, POOL, seed=random.randrange(10 ** 6),
                 first=int(d.get("first", 0)))
    b.interactive = True        # 真人操作：需要「指向」时弹选目标
    b.start_game()
    BATTLES[bid] = {"b": b, "deck0": deck0, "deck1": deck1}
    # 若 AI 先手，立即行动
    if b.current == 1:
        AI.ai_take_turn(b, 1)
        b.end_turn()
    return jsonify({"ok": True, "id": bid, "state": b.snapshot(0),
                    "foe_main": deck1["main"], "deck_notes": dnotes,
                    "foe_name": C.NATION_BY_CODE[deck1["main"]]["name"]})


def _b(bid):
    return BATTLES.get(bid, {}).get("b")


@app.get("/api/battle/<bid>")
def battle_state(bid):
    b = _b(bid)
    if not b:
        return jsonify({"ok": False, "msg": "对局不存在"}), 404
    return jsonify({"ok": True, "state": b.snapshot(0)})


@app.post("/api/battle/<bid>/action")
def battle_action(bid):
    b = _b(bid)
    if not b:
        return jsonify({"ok": False, "msg": "对局不存在"}), 404
    d = request.get_json(force=True) or {}
    act = d.get("type")
    if b.winner is not None:
        return jsonify({"ok": False, "msg": "对局已结束", "state": b.snapshot(0)})
    if b.current != 0:
        return jsonify({"ok": False, "msg": "不是你的回合", "state": b.snapshot(0)})
    try:
        if act == "deploy":
            ok, msg = b.deploy(0, int(d.get("i", -1)), int(d.get("slot", -1)),
                               choice=d.get("choice"))
        elif act == "move":
            ok, msg = b.move(0, int(d.get("uid", -1)), int(d.get("slot", -1)))
        elif act == "attack":
            ok, msg = b.attack(0, int(d.get("uid", -1)),
                               d.get("target_uid"), bool(d.get("target_hq")))
        elif act == "target":
            # 指向：玩家点了高亮单位之一
            ok, msg = b.choose_target(int(d.get("uid", -1)))
        elif act == "counter":
            ok, msg = b.activate_counter(0, int(d.get("i", -1)))
        elif act == "end":
            b.end_turn()
            ok, msg = True, "结束回合"
        else:
            ok, msg = False, f"未知行动 {act}"
    except Exception as e:                      # noqa: BLE001
        return jsonify({"ok": False, "msg": f"引擎异常：{e}", "state": b.snapshot(0)})

    # 玩家回合结束后交给 AI
    if ok and act == "end" and b.winner is None and b.current == 1:
        for _ in range(2):
            if b.current != 1 or b.winner is not None:
                break
            AI.ai_take_turn(b, 1)
            if b.winner is not None:
                break
            b.end_turn()
    return jsonify({"ok": ok, "msg": msg, "state": b.snapshot(0),
                    "winner": b.winner})


@app.post("/api/battle/<bid>/settle")
def battle_settle(bid):
    b = _b(bid)
    if not b:
        return jsonify({"ok": False, "msg": "对局不存在"}), 404
    main = BATTLES[bid]["deck0"]["main"]
    won = (b.winner == 0)
    kills = sum(1 for u in b.units_of(1) if not u.alive)
    dmg = R.HQ_DEFENSE - b.players[1].hq.hp
    res = PG.settle_battle(PROFILE, won, main, kills=2, hq_damage=max(0, dmg))
    NB.on_battle_end(PROFILE, won)     # 新手任务 Day1/Day2
    save()
    return jsonify({"ok": True, "won": won, **res})


# ------------------------------------------------------------------ 卡组持久化
DECKS_FILE = os.path.join(DATA, "decks_v2.json")


def _decks_file():
    u = SESSION.get("user")
    return os.path.join(DATA, f"decks_{re.sub(r'[^\w\u4e00-\u9fff-]', '_', u)}.json") if u else DECKS_FILE


def _load_decks():
    f = _decks_file()
    if os.path.exists(f):
        try:
            with open(f, encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:                      # noqa: BLE001
            return []
    return []


def _save_decks(decks):
    with open(_decks_file(), "w", encoding="utf-8") as fh:
        json.dump(decks, fh, ensure_ascii=False, indent=1)


@app.get("/api/decks")
def decks_list():
    return jsonify({"ok": True, "decks": _load_decks()})


@app.post("/api/decks")
def deck_save():
    d = request.get_json(force=True) or {}
    decks = _load_decks()
    deck = d.get("deck") or {}
    v = D.validate(deck, POOL)
    # 同名超限是硬规则（金卡 1 / 银卡 2 / 优秀 3 / 普通 4）：直接拒绝，不落盘
    if v.get("hard"):
        return jsonify({"ok": False, "msg": "同名超限：" + "；".join(v["hard"][:3]),
                        "errors": v["hard"], "validate": v}), 400
    item = {
        "id": d.get("id") or f"d{random.randrange(10 ** 7, 10 ** 8)}",
        "name": d.get("name") or "未命名卡组",
        "deck": deck,
    }
    item["ok"] = v["ok"]
    item["errors"] = v["errors"]
    item["summary"] = D.summarize(deck, POOL)
    item["stats"] = v.get("stats", {})
    decks = [x for x in decks if x["id"] != item["id"]]
    decks.insert(0, item)
    _save_decks(decks[:24])
    return jsonify({"ok": True, "deck": item, "decks": decks[:24]})


@app.post("/api/decks/delete")
def deck_delete():
    d = request.get_json(force=True) or {}
    decks = [x for x in _load_decks() if x["id"] != d.get("id")]
    _save_decks(decks)
    return jsonify({"ok": True, "decks": decks})


# ------------------------------------------------------------------ 匹配
OPP_TITLES = ["铁血", "钢铁", "苍鹰", "夜枭", "赤潮", "雷霆", "北风", "烈焰",
              "孤狼", "磐石", "猎鹰", "暗流", "曙光", "铁幕", "疾风", "寒霜"]
OPP_UNITS = ["第7装甲师", "近卫旅", "空降兵团", "海岸防线", "战略轰炸机队", "山地猎兵",
             "装甲教导师", "潜艇舰队", "机械化军", "游击纵队", "禁卫军团", "突击集群",
             "自行火炮旅", "直升机中队"]
RANKS = [("青铜", "III", 1), ("白银", "II", 2), ("黄金", "I", 3),
         ("铂金", "P", 4), ("钻石", "D", 5), ("元帅", "M", 6)]


def _deck_br(deck: dict) -> float:
    ws = [POOL[c]["weight"] for c in deck.get("cards", []) if c in POOL]
    return round(sum(ws) / max(1, len(ws)), 2)


def _nation_names(codes) -> list:
    out = []
    for c in codes or []:
        n = C.NATION_BY_CODE.get(c)
        if n:
            out.append(n["short"])
    return out


@app.post("/api/match/find")
def match_find():
    """模拟匹配：排队 → 分配对手 → 直接创建对局"""
    d = request.get_json(force=True) or {}
    mode = d.get("mode", "ai")            # ai=人机训练 / ranked=模拟排位
    rng = random.Random()
    wait = round(rng.uniform(1.4, 3.6), 1)
    time.sleep(wait)                      # 模拟队列等待

    deck0, deck1, dnotes = _mk_battle(d.get("deck") or {}, d.get("foe") or {})
    bid = f"m{len(BATTLES) + 1}_{rng.randrange(1000, 9999)}"
    first = rng.randrange(2)
    b = B.Battle(deck0, deck1, POOL, seed=random.randrange(10 ** 6), first=first)
    b.interactive = True        # 真人操作：需要「指向」时弹选目标
    b.start_game()
    BATTLES[bid] = {"b": b, "deck0": deck0, "deck1": deck1}
    if b.current == 1:
        AI.ai_take_turn(b, 1)
        b.end_turn()

    nm = C.NATION_BY_CODE[deck1["main"]]
    rk = rng.choice(RANKS)
    games = rng.randint(40, 1200)
    wins = int(games * rng.uniform(0.38, 0.72))
    opp = {
        "name": f"{rng.choice(OPP_TITLES)}·{rng.choice(OPP_UNITS)}",
        "nation": nm["name"], "nation_short": nm["short"], "nation_code": deck1["main"],
        "color": nm["color"], "style": nm["style"],
        "rank": rk[0], "rank_icon": rk[1], "rank_level": rk[2],
        "level": rng.randint(5, 96), "games": games, "wins": wins,
        "winrate": round(wins * 100 / games, 1),
        "br": _deck_br(deck1),
        "allies": _nation_names(deck1.get("allies")),
        "minors": _nation_names(deck1.get("minors")),
    }
    my = C.NATION_BY_CODE[deck0["main"]]
    return jsonify({
        "ok": True, "id": bid, "state": b.snapshot(0), "opponent": opp,
        "deck_notes": dnotes,
        "queue_time": wait, "queue_size": rng.randint(180, 3200), "mode": mode,
        "my": {"nation": my["name"], "nation_short": my["short"], "nation_code": deck0["main"],
               "color": my["color"], "br": _deck_br(deck0),
               "allies": _nation_names(deck0.get("allies")),
               "minors": _nation_names(deck0.get("minors"))},
    })


@app.post("/api/sim")
def sim():
    d = request.get_json(force=True) or {}
    n = max(1, min(60, int(d.get("n", 20))))
    mains = [m["code"] for m in C.nations_of(R.TIER_MAIN)]
    allies = [m["code"] for m in C.nations_of(R.TIER_ALLY)]
    rng = random.Random(d.get("seed", 5))
    wins = {0: 0, 1: 0, None: 0}
    turns = []
    for g in range(n):
        m0, m1 = rng.sample(mains, 2)
        d0 = D.auto_build(m0, POOL, [rng.choice(allies)], seed=g * 2 + 1)
        d1 = D.auto_build(m1, POOL, [rng.choice(allies)], seed=g * 2 + 2)
        b = B.Battle(d0, d1, POOL, seed=g + 1000, first=g % 2)
        b.start_game()
        t = 0
        while b.winner is None and t < 150:
            AI.ai_take_turn(b, b.current)
            b.end_turn()
            t += 1
        wins[b.winner] += 1
        turns.append(t)
    return jsonify({"n": n, "first_wins": wins[0], "second_wins": wins[1],
                    "timeout": wins[None],
                    "avg_turns": round(sum(turns) / len(turns), 1),
                    "min_turns": min(turns), "max_turns": max(turns)})


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "pool": len(POOL), "battles": len(BATTLES)})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5210))
    print(f"2039 v2 服务端启动： http://127.0.0.1:{port}/  （卡池 {len(POOL)} 张）")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
