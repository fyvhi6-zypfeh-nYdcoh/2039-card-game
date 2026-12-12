# e2e_demo.py - M1 E2E via JSON REST API with Bearer token auth
import json, sys, uuid, os, sqlite3
from pathlib import Path

BASE = Path(__file__).parent
os.chdir(BASE)
sys.path.insert(0, str(BASE))
os.environ["MOCK_MAIN_HOST"] = "http://localhost:5000"

import app as flask_app
APP = flask_app.app

def clean_db():
    conn = sqlite3.connect(str(BASE / "m1_demo.db"))
    conn.execute("DELETE FROM battle_log")
    conn.execute("DELETE FROM players")
    conn.commit(); conn.close()
    print("[CLEAN] DB wiped")

def api(client, token, method, path, data=None):
    url = path
    body = json.dumps(data or {}).encode() if data else None
    h = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    if method == "GET":
        rv = client.get(url, headers=h)
    else:
        rv = client.post(url, data=body, headers=h)
    try:
        rd = json.loads(rv.data.decode("utf-8", errors="replace"))
    except:
        rd = {}
    return rv.status_code, rd

def run():
    print("=" * 52)
    print("M1 E2E Demo - 5 battles")
    print("=" * 52)
    clean_db()

    client = APP.test_client()
    username = "demo_" + uuid.uuid4().hex[:8]

    # 1. Login
    rv = client.post("/api/login",
                     data=json.dumps({"username": username}).encode(),
                     headers={"Content-Type": "application/json"})
    rd = json.loads(rv.data.decode("utf-8", errors="replace"))
    token = rd.get("token", "")
    user_id = rd.get("user_id")
    print(f"[1] login: {rv.status_code} user_id={user_id} token={token[:16]}")

    # 2. Buy packs
    for i in range(3):
        code, rd = api(client, token, "POST", "/api/pack/buy", {"pack_type": "L1_REC"})
        n = len(rd.get("cards", []))
        bal = rd.get("new_balance", "?")
        print(f"[2.{i+1}] buy_pack: {code} drawn={n} balance={bal:,}" if isinstance(bal,int) else f"[2.{i+1}] buy_pack: {code} drawn={n} balance={bal}")

    # 3. Get cards + build top-20 deck
    code, rd = api(client, token, "GET", "/api/cards")
    cards = rd.get("cards", [])
    if cards:
        top20 = sorted(cards, key=lambda c: c.get("atk", 0), reverse=True)[:20]
        deck_ids = [c["card_id"] for c in top20]
    else:
        # fallback: generate from pool
        from card_pool import generate_baqian_pool
        all_cards = generate_baqian_pool(seed=42)
        top20 = sorted(all_cards, key=lambda c: c.atk, reverse=True)[:20]
        deck_ids = [c.card_id for c in top20]
    code, rd = api(client, token, "POST", "/api/deck", {"deck": deck_ids})
    top_atk = top20[0]["atk"] if cards else top20[0].atk
    print(f"[3] deck: {code} count={rd.get('count',0)} top_ATK={top_atk}")

    # 4. 5 battles
    wins = 0
    for g in range(1, 6):
        code, rd = api(client, token, "POST", "/api/battle/start", {})
        opp_name = rd.get("opponent", {}).get("name", "?")
        my_hp = rd.get("my_hp", "?")
        opp_hp = rd.get("opp_hp", "?")
        print(f"  battle[{g}]: {code} opp={opp_name} my_hp={my_hp} opp_hp={opp_hp}")

        if code != 200:
            print(f"    -> FAIL: {rd.get('error')}"); continue

        # Play rounds
        for rnd in range(1, 4):
            code2, rd2 = api(client, token, "POST", "/api/battle/round", {"action": "attack"})
            done = rd2.get("done", False)
            my_hp2 = rd2.get("my_hp", "?")
            opp_hp2 = rd2.get("opp_hp", "?")
            print(f"    round[{rnd}]: {code2} my={my_hp2} opp={opp_hp2} done={done}")
            if done: break

        # Result
        code3, rd3 = api(client, token, "GET", "/api/battle/result")
        if code3 == 200:
            won = rd3.get("won", False)
            delta = rd3.get("rank_delta", 0)
            reward = rd3.get("reward", 0)
            print(f"  battle[{g}] -> {'WIN' if won else 'LOSE'} delta={delta:+d} reward={reward:,}")
            if won: wins += 1
        else:
            print(f"  battle[{g}] result FAIL: {rd3.get('error')}")

    print(f"\n[RESULT] {wins}/5 wins")

    # 5. Final DB state
    conn = sqlite3.connect(str(BASE / "m1_demo.db"))
    conn.row_factory = sqlite3.Row
    for r in conn.execute("SELECT username,balance,rank_score,battle_count FROM players").fetchall():
        print(f"  [DB] {r['username']} balance={r['balance']:,} rank={r['rank_score']} battles={r['battle_count']}")
    bl = conn.execute("SELECT COUNT(*) as c FROM battle_log").fetchone()["c"]
    print(f"  [DB] battle_log rows={bl}")
    conn.close()

if __name__ == "__main__":
    run()
    sys.exit(0)
