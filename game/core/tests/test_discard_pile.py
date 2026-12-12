# -*- coding: utf-8 -*-
"""
弃牌堆公开可见测试
==================
· 随机弃牌、指令使用、单位被消灭、抽牌溢出都会进入弃牌堆
· snapshot 里我方/敌方都能看到弃了什么牌（含卡名/费用/类型/文本）
"""
import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import rules as R          # noqa: E402
from game.core import battle as B         # noqa: E402
from game.core import effects as E        # noqa: E402
from game.core.tests.test_effects import make_pool, make_battle  # noqa: E402

PASS = FAIL = 0


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


def t_random_discard():
    print("[随机弃牌 → 弃牌堆]")
    b = make_battle(make_pool())
    p, foe = b.players[0], b.players[1]
    before = len(foe.discard)
    ctx = {"pid": 0, "rng": b.rng, "source": None}
    E.run_steps(b, ctx, [{"op": "discard_random", "n": 2, "side": "enemy"}])
    check(len(foe.discard) == before + 2, "敌方弃 2 张进入弃牌堆", len(foe.discard))
    check(all("name" in c for c in foe.discard), "弃牌堆里的牌带卡名")


def t_snapshot_public():
    print("[snapshot 双方弃牌公开]")
    b = make_battle(make_pool())
    p, foe = b.players[0], b.players[1]
    # 我方弃 1 张、敌方弃 1 张
    p.to_discard({"id": "x", "name": "我方测试牌", "kind": R.KIND_UNIT,
                  "cost": 3, "atk": 2, "hp": 2, "rarity": "standard", "text": "测试"})
    foe.to_discard({"id": "y", "name": "敌方测试牌", "kind": R.KIND_ORDER,
                    "cost": 2, "rarity": "limited", "text": "测试指令"})
    snap_me = b.snapshot(0)
    snap_foe = b.snapshot(1)
    # 从我方视角：me.discard 是我方的，foe.discard 是敌方的
    check(any(c["name"] == "我方测试牌" for c in snap_me["me"]["discard"]),
          "我方视角能看到自己弃的牌")
    check(any(c["name"] == "敌方测试牌" for c in snap_me["foe"]["discard"]),
          "我方视角能看到对手弃的牌")
    # 从敌方视角：同样互换可见
    check(any(c["name"] == "敌方测试牌" for c in snap_foe["me"]["discard"]),
          "敌方视角能看到自己弃的牌")
    check(any(c["name"] == "我方测试牌" for c in snap_foe["foe"]["discard"]),
          "敌方视角能看到对手弃的牌")
    # 字段完整
    c = snap_me["foe"]["discard"][0]
    check(all(k in c for k in ("name", "kind", "cost", "atk", "hp", "text")),
          "弃牌视图字段完整（名/类型/费用/攻防/文本）", c)


def t_unit_death_to_discard():
    print("[单位被消灭 → 弃牌堆]")
    b = make_battle(make_pool())
    # 放一个我方单位，然后消灭
    card = next(c for c in b.pool.values() if c.get("kind") == R.KIND_UNIT and c["id"] != "test_effect_unit")
    u = b.summon(0, B._copy_card(card))
    before = len(b.players[0].discard)
    b._destroy(u)
    check(len(b.players[0].discard) == before + 1, "被消灭的单位进入弃牌堆")
    check(b.players[0].discard[-1]["id"] == card["id"], "弃牌堆里是被消灭的那张")


def t_order_to_discard():
    print("[指令使用 → 弃牌堆]")
    pool = make_pool()
    # 造一张无效果的指令
    order = {"id": "test_order", "name": "测试指令", "country": "test", "country_name": "测试邦",
             "tier": "main", "weight": 1.0, "rarity": "standard", "kind": R.KIND_ORDER,
             "unit_type": None, "unit_type_name": "", "cost": 1, "op_cost": 0,
             "atk": 0, "hp": 0, "keywords": [], "params": {}, "text": "指令测试",
             "effects": [], "order_effect": [], "cm_trigger": None}
    pool["test_order"] = order
    b = make_battle(pool)
    b.players[0].hand.insert(0, B._copy_card(order))
    b.players[0].kredits = 12
    before = len(b.players[0].discard)
    idx = next(i for i, c in enumerate(b.players[0].hand) if c["id"] == "test_order")
    b.deploy(0, idx)
    check(len(b.players[0].discard) == before + 1, "用过的指令进入弃牌堆")
    check(b.players[0].discard[-1]["name"] == "测试指令", "弃牌堆里是那张指令")


if __name__ == "__main__":
    t_random_discard()
    t_snapshot_public()
    t_unit_death_to_discard()
    t_order_to_discard()
    print(f"\n弃牌堆测试：PASS={PASS} FAIL={FAIL}")
    sys.exit(1 if FAIL else 0)
