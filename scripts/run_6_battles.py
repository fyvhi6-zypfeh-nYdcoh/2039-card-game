# -*- coding: utf-8 -*-
"""
每主国各跑一把实战（共 6 把）
=============================
用 6 套预设卡组，每个主国对战 AI 各打一局，验证：
  · 卡组可用、对局能正常分出胜负（无超时/崩溃）
  · 弃牌堆公开字段正常
  · 记录战绩与回合数
产出：data/battle_report_6.json
"""
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
from game.core import battle as B, ai as AI, deck as D, rules as R  # noqa: E402

POOL = D.load_pool(os.path.join(_ROOT, "data", "cards_v2.json"))
STARTERS = json.load(open(os.path.join(_ROOT, "data", "starter_decks.json"), encoding="utf-8"))
ALLOYS = ["wuhei", "baqian", "najia", "dalei", "moguo", "yixiwei"]


def find_ally(main):
    for a in ALLOYS:
        if a != main:
            return a
    return None


def run_one(deck0, main, foe_main, seed):
    ally = find_ally(main)
    deck1 = D.auto_build(foe_main, POOL, [ally], [], seed=seed + 100)
    b = B.Battle(deck0, deck1, POOL, seed=seed, first=0)
    b.start_game()
    t = 0
    t0 = time.time()
    while b.winner is None and t < 200:
        pid = b.current
        AI.ai_take_turn(b, pid)
        b.end_turn()
        t += 1
    elapsed = round(time.time() - t0, 2)
    snap = b.snapshot(0)
    return {
        "main": main, "foe": foe_main, "winner": b.winner,
        "turns": t, "elapsed_s": elapsed,
        "my_hp": b.players[0].hq.hp, "foe_hp": b.players[1].hq.hp,
        "my_discard": len(snap["me"]["discard"]),
        "foe_discard": len(snap["foe"]["discard"]),
        "timeout": b.winner is None,
        "log_tail": b.log[-3:],
    }


def main():
    reports = []
    foes = ["moguo", "najia", "wuhei", "yixiwei", "dalei", "baqian"]
    for i, d in enumerate(STARTERS):
        deck = d["deck"]
        r = run_one(deck, d["main"], foes[i % len(foes)], seed=1000 + i)
        r["deck_name"] = d["name"]
        r["style"] = d["style"]
        reports.append(r)
        outcome = "胜" if r["winner"] == 0 else ("负" if r["winner"] == 1 else "超时")
        print(f"[{i+1}/6] {d['name']:6s}（{d['main']}）vs {r['foe']:8s} → "
              f"{outcome} | {r['turns']} 回合 | 我方HP {r['my_hp']} 敌方HP {r['foe_hp']} "
              f"| 弃牌 我{r['my_discard']}/敌{r['foe_discard']} | {r['elapsed_s']}s")
    path = os.path.join(_ROOT, "data", "battle_report_6.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(reports, f, ensure_ascii=False, indent=1)
    wins = sum(1 for r in reports if r["winner"] == 0)
    timeouts = sum(1 for r in reports if r["timeout"])
    print(f"\n6 把实战完成：{wins} 胜 {6-wins-timeouts} 负 {timeouts} 超时")
    print(f"报告已写出：{path}")


if __name__ == "__main__":
    main()
