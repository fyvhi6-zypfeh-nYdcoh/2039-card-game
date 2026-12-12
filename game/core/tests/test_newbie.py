# -*- coding: utf-8 -*-
"""新手任务（3天）+ 预设卡组奖励 测试"""
import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import newbie as NB          # noqa: E402
from game.core import progression as PG     # noqa: E402
from game.core import deck as D             # noqa: E402

PASS = FAIL = 0
POOL = D.load_pool(os.path.join(_ROOT, "data", "cards_v2.json"))


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


def t_starters_valid():
    print("[6 套预设卡组：合法、低造价、各有流派]")
    starters = NB.load_starters()
    check(len(starters) == 6, "正好 6 套预设卡组", len(starters))
    mains = set()
    for d in starters:
        v = D.validate(d["deck"], POOL)
        s = v["stats"]
        check(v["ok"], f"{d['name']} 卡组合法", v["errors"][:2])
        check(s["avg_cost"] <= 3.0, f"{d['name']} 造价低（均费 {s['avg_cost']}）")
        mains.add(d["main"])
        check(d.get("name") and d.get("style") and d.get("desc"),
              f"{d['name']} 有流派名/风格/说明")
    check(len(mains) == 6, "6 套各属不同主国", mains)


def t_task_flow():
    print("[3 天任务流程]")
    pf = PG.Profile()
    pf.collection = {}
    st = NB.status(pf)
    check(st["step"] == 0 and not st["done"] and not st["ready"], "初始：第1天进行中")
    check(sum(1 for t in st["tasks"] if t["state"] == "active") == 1, "同时只有 1 个任务激活")
    # Day1：完成一场（输也算）
    NB.on_battle_end(pf, won=False)
    st = NB.status(pf)
    check(st["step"] == 1, "Day1 完成后进入 Day2")
    # Day2：必须赢
    NB.on_battle_end(pf, won=False)
    check(NB.status(pf)["step"] == 1, "Day2 输掉不推进")
    NB.on_battle_end(pf, won=True)
    check(NB.status(pf)["step"] == 2, "Day2 获胜后进入 Day3")
    # Day3：开包
    NB.on_pack_open(pf)
    st = NB.status(pf)
    check(st["step"] == 3 and st["ready"], "3 天全完成后可领取")


def t_claim():
    print("[领取预设卡组：获得卡组所有卡 + 任务结束]")
    pf = PG.Profile()
    pf.collection = {}
    NB.on_battle_end(pf, True)
    NB.on_battle_end(pf, True)
    NB.on_pack_open(pf)
    starters = NB.load_starters()
    d = starters[0]
    res = NB.claim(pf, d["key"], POOL)
    check(res["ok"], "领取成功", res.get("msg"))
    # 卡组里每张卡都进收藏
    from collections import Counter
    counts = Counter(d["deck"]["cards"])
    for cid, n in counts.items():
        check(pf.collection.get(cid, 0) >= n, f"{POOL[cid]['name']} 获得 {n} 张",
              pf.collection.get(cid, 0))
    st = NB.status(pf)
    check(st["done"] and not st["ready"], "领取后新手任务结束")
    check(st["claimed"] == d["key"], "记录领取的卡组")
    # 重复领取被拒
    res2 = NB.claim(pf, starters[1]["key"], POOL)
    check(not res2["ok"], "不能重复领取")
    # 未完成不能领取
    pf2 = PG.Profile()
    pf2.collection = {}
    check(not NB.claim(pf2, starters[0]["key"], POOL)["ok"], "未完成任务不能领取")


if __name__ == "__main__":
    t_starters_valid()
    t_task_flow()
    t_claim()
    print(f"\n新手任务测试：PASS={PASS} FAIL={FAIL}")
    sys.exit(1 if FAIL else 0)
