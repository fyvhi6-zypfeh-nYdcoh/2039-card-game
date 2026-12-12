# -*- coding: utf-8 -*-
"""
AI 自动对战回归：确认数值改动后对局仍能正常收敛（无超时、先手后手不失衡）
用法： python game/core/tests/test_ai_regression.py [局数]
"""
import os
import sys
import random
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))))

from game.core import deck as D
from game.core import battle as B
from game.core import rules as R
from game.core import countries as C

POOL = D.load_pool()
MAX_TURNS = 60
N = int(sys.argv[1]) if len(sys.argv) > 1 else 80


def ai_turn(bt: B.Battle, pid: int, rng: random.Random):
    """贪心 AI：先铺场 → 推进前线 → 能打总部就打总部，否则换掉最肥的敌人"""
    # 1) 部署：贵的先下
    idxs = list(range(len(bt.players[pid].hand)))
    idxs.sort(key=lambda i: -(bt.players[pid].hand[i].get("cost") or 0))
    for i in idxs:
        ok, _ = bt.can_deploy(pid, i)
        if ok:
            bt.deploy(pid, i, -1)
    # 2) 推进：支援线单位往前线挪
    for u in list(bt.units_of(pid)):
        if u.is_hq or u.line == B.LINE_FRONT:
            continue
        ok, _ = bt.can_move(pid, u.uid)
        if ok:
            bt.move(pid, u.uid, -1)
    # 3) 攻击
    for u in list(bt.units_of(pid)):
        if u.is_hq:
            continue
        guard = 0
        while guard < 4:
            guard += 1
            legal = bt.legal_targets(pid, u.uid)
            if not legal:
                break
            hq = [t for t in legal if t["is_hq"]]
            if hq:
                bt.attack(pid, u.uid, target_hq=True)
                continue
            # 优先能白吃的（攻击力 ≥ 对方防御），其次打最肥的
            killable = [t for t in legal if u.atk >= t["hp"]]
            tgt = max(killable or legal, key=lambda t: t["atk"])
            before = tgt["uid"]
            ok, _ = bt.attack(pid, u.uid, target_uid=before)
            if not ok:
                break
    bt.end_turn()


def one_game(seed: int) -> dict:
    rng = random.Random(seed)
    mains = [n["code"] for n in C.nations_of(R.TIER_MAIN)]
    a, b = rng.sample(mains, 2)
    d0 = D.auto_build(a, POOL)
    d1 = D.auto_build(b, POOL)
    bt = B.Battle(d0, d1, POOL, seed=seed)
    bt.start_game()
    turns = 0
    while bt.winner is None and turns < MAX_TURNS:
        ai_turn(bt, bt.current, rng)
        turns += 1
    return {"turns": turns, "winner": bt.winner, "timeout": bt.winner is None,
            "first": 0 if turns == 0 else None}


def main():
    res = [one_game(1000 + i) for i in range(N)]
    timeouts = sum(r["timeout"] for r in res)
    avg = sum(r["turns"] for r in res) / N
    w = Counter(r["winner"] for r in res)
    print(f"对局 {N} 局：平均 {avg:.1f} 回合，超时 {timeouts} 局")
    print(f"胜负分布：{dict(w)}")
    ok = timeouts == 0 and abs(w.get(0, 0) - w.get(1, 0)) <= N * 0.35
    print("✓ 回归通过" if ok else "✗ 回归异常（超时或先手后手失衡）")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
