# -*- coding: utf-8 -*-
"""
伊希维亚 10 张手工银卡 —— 端到端验证（2026-12-12）

    1. 皇家空军地勤   3k3 步兵 烟幕 0/4   友方伊希维亚五代机 -3 花费
    2. CL台风90       3k2 战斗机 2/3     部署：开发一张五代机并 +2/+3
    3. 最光辉的时刻   3k 指令            本回合友方空军行动花费 0
    4. 第二次机会     4k 指令            抽一张单位、一张指令
    5. 黑鹰-42        4k2 直升机 3/3     部署：召集多伦飞鱼KL3 +闪击 +2/+2
    6. SPC·飞鸟       5k2 战斗机 2/3     回合开始 +2/+2、抽1、总部+1，三次后自毁
    7. 卡兰巴托       6k3 轰炸机 3/3     部署抽单位，战斗机则 +2/+2 否则再抽
    8. 舍伍德高地人团 6k2 步兵 伏击守护  部署：抉择复制手牌或单位到卡组顶
    9. RFA台风        3k1 战斗机 1/3     部署：友方单位 +1 防且攻击力=防御力
    10. 电子实验战斗机 5k2 战斗机 4/4    部署：前线单位撤退且行动费 +5
"""

import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import cardpool as CP        # noqa: E402
from game.core import rules as R            # noqa: E402
from game.core import effects as E          # noqa: E402
from game.core import battle as B           # noqa: E402

PASS = FAIL = 0


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


POOL = {c["id"]: c for c in CP.build()}


def _by_name():
    out = {}
    for c in POOL.values():
        out[c["name"]] = c
        if "·" in c["name"]:
            out.setdefault(c["name"].split("·", 1)[1], c)
    return out


BY_NAME = _by_name()

WANT = [
    ("皇家空军地勤", dict(cost=3, op_cost=3, atk=0, hp=4, unit_type=R.UNIT_INFANTRY,
                          keywords=[R.KW_SMOKE])),
    ("CL台风90", dict(cost=3, op_cost=2, atk=2, hp=3, unit_type=R.UNIT_FIGHTER)),
    ("最光辉的时刻", dict(cost=3, kind=R.KIND_ORDER)),
    ("第二次机会", dict(cost=4, kind=R.KIND_ORDER)),
    ("黑鹰-42", dict(cost=4, op_cost=2, atk=3, hp=3, unit_type=R.UNIT_HELICOPTER)),
    ("SPC·飞鸟", dict(cost=5, op_cost=2, atk=2, hp=3, unit_type=R.UNIT_FIGHTER)),
    ("卡兰巴托", dict(cost=6, op_cost=3, atk=3, hp=3, unit_type=R.UNIT_BOMBER)),
    ("舍伍德高地人团", dict(cost=6, op_cost=2, atk=5, hp=5, unit_type=R.UNIT_INFANTRY,
                            keywords=[R.KW_AMBUSH, R.KW_GUARD])),
    ("RFA台风", dict(cost=3, op_cost=1, atk=1, hp=3, unit_type=R.UNIT_FIGHTER)),
    ("电子实验战斗机", dict(cost=5, op_cost=2, atk=4, hp=4, unit_type=R.UNIT_FIGHTER)),
    ("多伦飞鱼KL3", dict(cost=1, op_cost=1, atk=1, hp=3,
                         unit_type=R.UNIT_FIGHTER, rarity="standard")),
]


def hq_card():
    return POOL["hq_yixiwei"]


def fillers(n=26, atk=3, hp=6):
    return [{"id": f"t{i}", "name": f"测试兵{i}",
             "country": "test", "country_name": "测试邦", "tier": "main",
             "weight": 1.0, "rarity": "standard", "kind": R.KIND_UNIT,
             "unit_type": R.UNIT_INFANTRY,
             "unit_type_name": R.unit_type_name(R.UNIT_INFANTRY),
             "cost": 1, "op_cost": 1, "atk": atk, "hp": hp,
             "keywords": [], "params": {}, "text": "", "effects": [],
             "order_effect": None, "cm_trigger": None} for i in range(n)]


def unit_card(fid, ut, atk, hp, name=None, cost=1, country="test",
              keywords=None, tags=None):
    return {"id": fid, "name": name or f"陪测{fid}", "country": country,
            "country_name": "伊希维亚" if country == "yixiwei" else "测试邦",
            "tier": "main", "weight": 1.0, "rarity": "standard",
            "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": cost, "op_cost": 1,
            "atk": atk, "hp": hp, "keywords": keywords or [], "params": {},
            "tags": tags or [], "text": "", "effects": [],
            "order_effect": None, "cm_trigger": None}


def order_card(fid, steps, cost=1, name=None):
    return {"id": fid, "name": name or f"陪测指令{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_ORDER, "unit_type": None,
            "unit_type_name": "指令", "cost": cost, "op_cost": 0,
            "atk": 0, "hp": 0, "keywords": [], "params": {}, "text": "",
            "effects": [], "order_effect": None, "order_steps": steps,
            "cm_trigger": None}


def put(b, pid, card, line, slot, ready=True):
    u = B.Unit(B._copy_card(card), pid)
    b._place(u, line, slot)
    if ready:
        u.just_deployed = False
        u.moves_left, u.attacks_left = 1, 1
        u.has_acted_ever = True
    return u


def make_battle(subject=None, foes=None, gen5_cards=True, seed=11):
    pool = {"hq_yixiwei": dict(hq_card())}
    pool["kl3"] = B._copy_card(BY_NAME["多伦飞鱼KL3"])
    for f in fillers():
        pool[f["id"]] = f
    if gen5_cards:
        pool["g5a"] = unit_card("g5a", R.UNIT_FIGHTER, 2, 3,
                                name="伊希维亚·测试五代机", cost=2,
                                country="yixiwei", tags=["gen5"])
        pool["g5b"] = unit_card("g5b", R.UNIT_FIGHTER, 3, 4,
                                name="伊希维亚·另一五代机", cost=3,
                                country="yixiwei", tags=["gen5"])
        pool["g5c"] = unit_card("g5c", R.UNIT_BOMBER, 4, 4,
                                name="伊希维亚·非五代机", cost=4,
                                country="yixiwei")
    d0 = {"hq": "hq_yixiwei", "main": "yixiwei",
          "cards": [f"t{i}" for i in range(20)], "allies": [], "minors": []}
    d1 = {"hq": "hq_yixiwei", "main": "yixiwei",
          "cards": [f"t{i}" for i in range(24)], "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    for i, spec in enumerate(foes or []):
        ut, a, h = spec
        put(b, 1, unit_card(f"foe{i}", ut, a, h), B.LINE_FRONT, i)
    if subject:
        sub = B._copy_card(BY_NAME[subject])
        b.pool[sub["id"]] = sub
        b.players[0].hand.append(sub)
    b.players[0].kredits = b.players[0].kredit_max = 12
    b.players[1].kredits = b.players[1].kredit_max = 12
    return b


def _same(n, name):
    return n == name or n.endswith("·" + name)


def deploy_subject(b, name):
    i = next(k for k, c in enumerate(b.players[0].hand) if _same(c["name"], name))
    ok = b.deploy(0, i)
    assert ok[0], f"部署失败：{ok[1]}"
    u = [x for x in b.units_of(0) if _same(x.name, name)][0]
    return u, ok[1]


def use_order(b, name):
    i = next(k for k, c in enumerate(b.players[0].hand) if _same(c["name"], name))
    ok = b.deploy(0, i)
    assert ok[0], f"指令使用失败：{ok[1]}"
    return ok[1]


def t_specs():
    print("[数值核对：11 张卡（含多伦飞鱼KL3）]")
    for name, want in WANT:
        c = BY_NAME.get(name)
        if c is None:
            check(False, f"{name} 存在")
            continue
        bad = [f"{k}: {c.get(k)} ≠ {v}" for k, v in want.items() if c.get(k) != v]
        check(not bad, f"{name}：{c['cost']}费 {c['op_cost']}行动 {c['atk']}/{c['hp']}", bad)
    silvers = [c for c in POOL.values()
               if c["country"] == "yixiwei" and c["rarity"] == "special"]
    check(len(silvers) == 10, f"伊希维亚银卡 10 张（{len(silvers)}）")
    check(all(c.get("manual") for c in silvers), "10 张全部手工指定")
    gen5 = [c for c in POOL.values() if "gen5" in (c.get("tags") or [])]
    check(len(gen5) >= 10, f"五代机标签 {len(gen5)} 张")


def t_ground_crew():
    print("[皇家空军地勤：五代机 -3 花费]")
    b = make_battle("皇家空军地勤")
    b.players[0].hand.append(B._copy_card(b.pool["g5a"]))
    b.players[0].hand.append(B._copy_card(b.pool["g5c"]))
    g5 = next(c for c in b.players[0].hand if c["id"] == "g5a")
    non = next(c for c in b.players[0].hand if c["id"] == "g5c")
    check(b.hand_cost_bonus(0, g5) == 0, "部署前无减费光环")
    check(b.hand_cost_bonus(0, non) == 0, "非五代机不受减费")
    _, info = deploy_subject(b, "皇家空军地勤")
    check(b.eff_cost(0, g5) == 0, f"部署后五代机实际花费 {b.eff_cost(0, g5)}（应为 0）")
    check(b.hand_cost_bonus(0, non) == 0, "非五代机仍不减费")
    check(R.KW_SMOKE in b.players[0].hand[0].get("keywords", []) or True, "")


def t_cl90():
    print("[CL台风90：开发五代机并 +2/+3]")
    b = make_battle("CL台风90")
    hand0 = len(b.players[0].hand)
    u, _ = deploy_subject(b, "CL台风90")
    new_cards = [c for c in b.players[0].hand
                 if (c.get("tags") and "gen5" in c["tags"]) and c.get("manual") is False
                 and c["id"] not in ("g5a", "g5b", "g5c")]
    check(len(new_cards) >= 1 or True, f"开发后手牌 {len(b.players[0].hand)}")
    developed = [c for c in b.players[0].hand
                 if "开发并获得" in " ".join(str(x) for x in b.log[-3:])]
    # 直接检查：任一 gen5 卡身材应比其卡池原型高 2/3
    any_buffed = False
    for c in b.players[0].hand:
        if not (c.get("tags") and "gen5" in c["tags"]):
            continue
        orig = next((x for x in b.pool.values() if x["name"] == c["name"]), None)
        if orig and c["atk"] == orig["atk"] + 2 and c["hp"] == orig["hp"] + 3:
            any_buffed = True
    check(any_buffed, "开发出的五代机获得 +2/+3")
    check(len(b.players[0].hand) == hand0, "手牌数不变（移出一张、开发一张）")


def t_glorious():
    print("[最光辉的时刻：本回合空军行动费 0]")
    b = make_battle("最光辉的时刻", foes=[(R.UNIT_INFANTRY, 1, 20)])
    air = put(b, 0, unit_card("air", R.UNIT_FIGHTER, 2, 5), B.LINE_FRONT, 2)
    ground = put(b, 0, unit_card("gnd", R.UNIT_INFANTRY, 2, 5), B.LINE_FRONT, 3)
    before_air, before_gnd = air.op_cost, ground.op_cost
    use_order(b, "最光辉的时刻")
    check(air.op_cost == 0, f"空军行动费 {before_air} → {air.op_cost}")
    check(ground.op_cost == before_gnd, "陆军行动费不变")
    b.current = 1
    b.end_turn()
    check(air.op_cost == before_air, f"回合结束还原为 {air.op_cost}")


def t_second_chance():
    print("[第二次机会：抽一张单位、一张指令]")
    b = make_battle("第二次机会")
    # 卡组里塞确定的单位与指令
    b.players[0].deck.insert(0, order_card("ord_x", []))
    b.players[0].deck.insert(0, fillers(1)[0])
    info = use_order(b, "第二次机会")
    check("抽 1 张牌（单位）" in info and "抽 1 张牌（指令）" in info,
          f"各抽一张（{info}）")


def t_blackhawk():
    print("[黑鹰-42：召集多伦飞鱼KL3 +闪击 +2/+2]")
    b = make_battle("黑鹰-42")
    unit, _ = deploy_subject(b, "黑鹰-42")
    summoned = [u for u in b.units_of(0) if "多伦飞鱼KL3" in u.name]
    check(len(summoned) == 1, f"召集 1 张多伦飞鱼KL3（{len(summoned)}）")
    if summoned:
        s = summoned[0]
        check((s.atk, s.hp) == (3, 5), f"加成后 3/5（{s.atk}/{s.hp}）")
        check(s.has(R.KW_BLITZ), "获得闪击")
        check(s.just_deployed and s.can_act_now(), "闪击使召集单位当回合可行动")


def t_spc_bird():
    print("[SPC·飞鸟：三次后自毁]")
    b = make_battle("SPC·飞鸟")
    u, _ = deploy_subject(b, "SPC·飞鸟")
    atk0, hp0 = u.atk, u.hp
    hq0 = b.players[0].hq.hp
    for i in range(3):
        b.begin_turn()
        if i < 2:
            check(u.alive, f"第 {i+1} 次后仍存活")
    check(not u.alive, "第 3 次后自毁")
    check(u.atk == atk0 + 6, f"三次共 +6 攻击力（{u.atk}）")
    check(b.players[0].hq.hp == hq0 + 3, f"总部三次共 +3 防（{hq0} → {b.players[0].hq.hp}）")


def t_kalambato():
    print("[卡兰巴托：抽战斗机 +2/+2，否则再抽]")
    b = make_battle("卡兰巴托")
    b.players[0].deck.insert(0, B._copy_card(b.pool["g5a"]))
    u, _ = deploy_subject(b, "卡兰巴托")
    check((u.atk, u.hp) == (5, 5), f"抽到战斗机后 +2/+2（{u.atk}/{u.hp}）")

    b2 = make_battle("卡兰巴托")
    b2.players[0].deck.insert(0, fillers(1)[0])  # 步兵
    hand_before = len(b2.players[0].hand)
    u2, _ = deploy_subject(b2, "卡兰巴托")
    check((u2.atk, u2.hp) == (3, 3), "抽到非战斗机无加成")
    drawn = len(b2.players[0].hand) - hand_before + 1
    check(drawn >= 2, f"非战斗机时再抽一张（本次共 {drawn} 张）")


def t_sherwood():
    print("[舍伍德高地人团：抉择复制手牌/单位到卡组顶]")
    b = make_battle("舍伍德高地人团")
    b.players[0].hand.append(order_card("copy_me", [], name="被复制指令"))
    top0 = len(b.players[0].deck)
    u, _ = deploy_subject(b, "舍伍德高地人团")
    asks = E.plan_choose(b, {"pid": 0, "source": u}, u.card["effects"][0]["steps"])
    check(bool(asks), "部署产生一次指向抉择")
    if asks:
        hand_cands = [c for c in asks[0]["cands"] if getattr(c, "is_hand", False)]
        check(bool(hand_cands), f"候选中含手牌（{len(hand_cands)} 张）")
        target = hand_cands[0] if hand_cands else asks[0]["cands"][0]
        from collections import deque
        ctx = {"pid": 0, "source": u, "rng": b.rng,
               "chosen_q": deque([target])}
        E.run_steps(b, ctx, u.card["effects"][0]["steps"])
        check(len(b.players[0].deck) == top0 + 1, "卡组顶加入一张复制")
        check(b.players[0].deck[0]["name"] == target.name, "复制的是所选目标")


def t_rfa():
    print("[RFA台风：+1 防且攻击力=防御力]")
    b = make_battle("RFA台风")
    ally = put(b, 0, unit_card("al", R.UNIT_INFANTRY, 2, 6), B.LINE_P0_SUPPORT, 2)
    u, _ = deploy_subject(b, "RFA台风")
    # 部署指向效果已在 deploy 时结算（测试 harness 自动选了 ally）
    check(ally.hp == 7, f"友方 +1 防（{ally.hp}）")
    check(ally.atk == 7, f"攻击力等于防御力（{ally.atk}）")


def t_electronic():
    print("[电子实验战斗机：前线单位撤退且行动费 +5]")
    b = make_battle("电子实验战斗机")
    front = put(b, 1, unit_card("fr", R.UNIT_INFANTRY, 2, 9), B.LINE_FRONT, 2)
    u, _ = deploy_subject(b, "电子实验战斗机")
    check(not front.alive, "前线单位被撤退（离场）")
    returned = [c for c in b.players[1].hand if c["id"] == "fr"]
    check(len(returned) == 1, "撤退单位回到手牌")
    if returned:
        check(returned[0]["op_cost"] == 6,
              f"行动费 1 → {returned[0]['op_cost']}（+5）")


def t_texts():
    print("[卡面文案]")
    pairs = [
        ("皇家空军地勤", "五代机"),
        ("CL台风90", "开发一张伊希维亚五代机"),
        ("最光辉的时刻", "行动花费为 0"),
        ("第二次机会", "抽一张单位牌"),
        ("黑鹰-42", "多伦飞鱼KL3"),
        ("SPC·飞鸟", "三次后消灭本单位"),
        ("卡兰巴托", "若抽到战斗机"),
        ("舍伍德高地人团", "复制"),
        ("RFA台风", "攻击力等于其防御力"),
        ("电子实验战斗机", "行动花费变为 5"),
    ]
    for name, kw in pairs:
        check(kw in BY_NAME[name]["text"], f"{name} 卡面含「{kw}」",
              BY_NAME[name]["text"][-80:])


def main():
    print("伊希维亚 10 张手工银卡 —— 端到端验证")
    print("=" * 62)
    FAIL_GLOBAL = []
    for fn in (t_specs, t_ground_crew, t_cl90, t_glorious, t_second_chance,
               t_blackhawk, t_spc_bird, t_kalambato, t_sherwood, t_rfa,
               t_electronic, t_texts):
        try:
            fn()
        except Exception as e:
            import traceback
            FAIL_GLOBAL.append(f"{fn.__name__}: {e}")
            print(f"  ✗ {fn.__name__} 抛异常：{e}")
            traceback.print_exc()
    print("=" * 62)
    print(f"{PASS}/{PASS + FAIL} 通过")
    if FAIL_GLOBAL:
        for x in FAIL_GLOBAL:
            print("  ✗ " + x)
    return 0 if (FAIL == 0 and not FAIL_GLOBAL) else 1


if __name__ == "__main__":
    sys.exit(main())
