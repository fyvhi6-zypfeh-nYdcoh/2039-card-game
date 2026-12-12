#!/usr/bin/env python3
"""
demo_driver.py — M1 Demo 端到端驱动脚本
走完全流程：注册登录 → 同步 → 购买L1卡包×3 → 编队 → 战斗×5 → 输出战绩报告
"""

import json
import sys
import time
import uuid
import urllib.request
from pathlib import Path

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))

# ─── 依赖检查 ──────────────────────────────────────────────────────────────

def check_deps():
    missing = []
    for m in ("flask", "requests"):
        try:
            __import__(m)
        except ImportError:
            missing.append(m)
    if missing:
        print(f"[ERROR] 缺少依赖: {', '.join(missing)}")
        print("  安装命令: python3 -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple flask requests")
        sys.exit(1)

check_deps()

import requests
from card_pool import generate_baqian_pool, apply_pity, CardInstance
from rank import get_rank_info, apply_battle_result
from economy import format_balance
from battle_engine import resolve_battle, simulate_opponent_deck, NUM_LANES

MOCK_HOST  = "http://localhost:5000"
DEMO_HOST  = "http://localhost:5001"

# ─── HTTP helpers ──────────────────────────────────────────────────────────

def post(url, data=None, json=None, cookies=None, timeout=10):
    kwargs = {"timeout": timeout}
    if data:    kwargs["data"]    = data
    if json:    kwargs["json"]    = json
    if cookies: kwargs["cookies"] = cookies
    return requests.post(url, **kwargs)

def get(url, params=None, cookies=None, timeout=10):
    kwargs = {"timeout": timeout}
    if params:  kwargs["params"]  = params
    if cookies: kwargs["cookies"] = cookies
    return requests.get(url, **kwargs)

# ─── 核心流程 ──────────────────────────────────────────────────────────────

def run_full_demo(username="demo_pilot", n_battles=5):
    session = requests.Session()
    results = []

    # ① 登录
    print(f"\n{'='*50}")
    print(f"【步骤1】登录 /login")
    r = session.post(f"{DEMO_HOST}/login", data={"username": username})
    print(f"  → HTTP {r.status_code}  → redirect to {r.url}")
    cookies = session.cookies.get_dict()

    # ② 同步
    print(f"\n{'='*50}")
    print(f"【步骤2】同步 /sync")
    r = session.get(f"{DEMO_HOST}/sync", cookies=cookies)
    print(f"  → HTTP {r.status_code}")

    # ③ 购买 L1 卡包 ×3
    print(f"\n{'='*50}")
    print(f"【步骤3】购买3个L1卡包")
    for i in range(1, 4):
        r = session.post(f"{DEMO_HOST}/buy_pack",
                        data={"pack_type": "L1_REC"},
                        cookies=cookies)
        print(f"  第{i}包 → HTTP {r.status_code}")

    # ④ 读取玩家卡组
    print(f"\n{'='*50}")
    print(f"【步骤4】读取卡组")
    import sqlite3, os
    db_path = BASE / "m1_demo.db"
    if db_path.exists():
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT cards, deck, balance, rank_score FROM players WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()
        if row:
            all_cards = json.loads(row["cards"] or "[]")
            print(f"  拥有卡牌: {len(all_cards)} 张")
            # 编入前20张（demo用）
            top20 = all_cards[:20]
            # 更新牌组
            r = session.post(f"{DEMO_HOST}/update_deck",
                            data=[("deck_card", c) for c in top20],
                            cookies=cookies)
            print(f"  编队20张 → HTTP {r.status_code}")
        else:
            print("  [WARN] 未找到玩家记录，跳过战斗")
            return results
    else:
        print(f"  [WARN] m1_demo.db 不存在: {db_path}")
        return results

    # ⑤ 战斗 × n_battles
    print(f"\n{'='*50}")
    print(f"【步骤5】开始 {n_battles} 场战斗")

    for b in range(1, n_battles + 1):
        print(f"\n  ── 第{b}场 ──")
        # 发起战斗（POST /start_battle）
        r = session.post(f"{DEMO_HOST}/start_battle", cookies=cookies)
        print(f"  开始 → HTTP {r.status_code}")

        # 简化：直接 POST /play_round 四次触发结算
        for step in range(1, 5):
            r = session.post(f"{DEMO_HOST}/play_round", cookies=cookies)
            # step≥3 时会触发 _resolve_battle_end，返回 result 页面
            if "result" in r.url or step >= 3:
                break

        # 读取战斗结果（从 DB）
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        last = conn.execute(
            "SELECT * FROM battle_log WHERE user_id = (SELECT user_id FROM players WHERE username = ?) "
            "ORDER BY id DESC LIMIT 1",
            (username,)
        ).fetchone()
        conn.close()

        if last:
            won   = bool(last["won"])
            delta = last["rank_delta"]
            reward = last["reward"]
            ts    = last["ts"]
            print(f"  胜负: {'胜' if won else '负'} | 段位变化: {'+' if delta>=0 else ''}{delta} | 奖励: {reward:,} | {ts}")
            results.append({"battle": b, "won": won, "rank_delta": delta, "reward": reward})

        # 重置 session battle 状态（下一场重新 start_battle）
        # 访问 /sync 重置 battle_step
        session.get(f"{DEMO_HOST}/sync", cookies=cookies)

    # ─── 汇总报告 ─────────────────────────────────────────────────────────
    wins   = sum(1 for r in results if r["won"])
    losses = len(results) - wins

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    final = conn.execute(
        "SELECT balance, rank_score FROM players WHERE username = ?", (username,)
    ).fetchone()
    conn.close()

    rank_info = get_rank_info(final["rank_score"]) if final else None

    print(f"\n{'='*50}")
    print(f"【战斗报告】{n_battles}场 {wins}胜 {losses}负")
    print(f"  最终余额 : {format_balance(final['balance']) if final else 'N/A'}")
    print(f"  最终段位 : {rank_info.label if rank_info else 'N/A'} (分数: {final['rank_score'] if final else 'N/A'})")
    print(f"{'='*50}\n")

    return results


# ─── 主入口 ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--battles", type=int, default=5)
    ap.add_argument("--user",    default="demo_pilot")
    args = ap.parse_args()

    print("╔══════════════════════════════════════╗")
    print("║   2039 白迁 Demo 端到端验证驱动       ║")
    print("╚══════════════════════════════════════╝")
    print("前置条件:")
    print(f"  Mock主站  → http://localhost:5000")
    print(f"  Demo服务   → http://localhost:5001")
    print()

    # 前置检查
    try:
        r = requests.post(f"{MOCK_HOST}/api/auth/verify_token",
                          json={"username": "probe"}, timeout=3)
        print(f"[OK] Mock主站 HTTP {r.status_code}")
    except Exception as e:
        print(f"[FAIL] Mock主站连接失败: {e}")
        print("启动命令: python3 mock_main_station.py")
        sys.exit(1)

    try:
        r = requests.get(f"{DEMO_HOST}/", timeout=3)
        print(f"[OK] Demo服务  HTTP {r.status_code}")
    except Exception as e:
        print(f"[FAIL] Demo服务连接失败: {e}")
        print("启动命令: python3 app.py")
        sys.exit(1)

    run_full_demo(username=args.user, n_battles=args.battles)
