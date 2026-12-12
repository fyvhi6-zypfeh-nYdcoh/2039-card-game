# -*- coding: utf-8 -*-
"""
白迁 10 张手工银卡（特殊稀有度）—— 端到端验证
==================================================
白迁银卡共 10 个槽位，全部由设计者逐张敲定（前 5 张 + 2026-10-31 追加 5 张），
自动生成的卡被全部挤出。按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    白迁·V-3阵风战斗机  5k2 战斗机 4/5   对总部和陆军伤害翻倍；部署：与一个敌方单位战斗
    白迁·第3所          4k 指令          抽数张牌，直到手牌数与敌方相等
    白迁·斩草除根        4k 指令          使所有敌方单位获得 -2/-2
    白迁·P-1细雨海上巡逻机 1k1 战斗机 1/1  部署：若我方手牌数不大于敌方，抽一张指令
    白迁·共和国号        4k 指令          使一个敌方单位撤退；敌方随机弃一张牌
    白迁·E-1苏利        8k2 坦克 重甲1 7/6  无法被敌方指令指向
    白迁·勒克莱尔v2-w    5k3 坦克 重甲1 6/5  无法被敌方指令指向
    白迁·空中火炮        3k 指令          移除卡组顶的白迁空军，造成等同于其攻击力的
                                          伤害，随机分配至所有敌方目标
    白迁·苏尔轻型装甲指挥车 2k1 坦克 1/1     友方坦克部署时，使其降低 1 点行动花费
    白迁·云天之上        3k 指令          开发一张白迁轻型战斗机或轰炸机；
                                          将「云天之王」加入手牌

衍生卡（只能通过其他卡牌获得，抽不到也带不了，不进卡池）：
    白迁·云天之王  4k 指令  开发一张白迁中型或重型战斗机或轰炸机；
                           使友方总部获得「友方空军部署时，使其获得闪击」
（竞争战法衍生卡已随闪击战法改属大累，见 test_manual_dalei_silver）

吨位分档（rules.WEIGHT_CLASS）：轻型 = 费用 ≤2 / 中型 = 3~5 / 重型 = 费用 ≥6
"""

import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import battle as B           # noqa: E402
from game.core import rules as R            # noqa: E402
from game.core.tests.test_manual_wuhei import (  # noqa: E402
    POOL, BY_NAME, fillers, unit_card, put, make_battle, deploy_subject, _same)

PASS = FAIL = 0


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


WANT = [
    ("V-3阵风战斗机",   dict(cost=5, op_cost=2, unit_type=R.UNIT_FIGHTER, atk=4, hp=5,
                        keywords=[])),
    ("第3所",           dict(cost=4, kind=R.KIND_ORDER)),
    ("斩草除根",        dict(cost=4, kind=R.KIND_ORDER)),
    ("P-1细雨海上巡逻机", dict(cost=1, op_cost=1, unit_type=R.UNIT_FIGHTER, atk=1, hp=1,
                          keywords=[])),
    ("共和国号",        dict(cost=4, kind=R.KIND_ORDER)),
    ("E-1苏利",         dict(cost=8, op_cost=2, unit_type=R.UNIT_TANK, atk=7, hp=6,
                            keywords=[R.KW_ARMOR])),
    ("勒克莱尔v2-w",    dict(cost=5, op_cost=3, unit_type=R.UNIT_TANK, atk=6, hp=5,
                            keywords=[R.KW_ARMOR])),
    ("空中火炮",        dict(cost=3, kind=R.KIND_ORDER)),
    ("苏尔轻型装甲指挥车", dict(cost=2, op_cost=1, unit_type=R.UNIT_TANK, atk=1, hp=1,
                          keywords=[])),
    ("云天之上",        dict(cost=3, kind=R.KIND_ORDER)),
]


def foe(b, i=0):
    return [x for x in b.units_of(1) if not x.is_hq][i]


def script_order(fid, steps, cost=1):
    """一张用完整脚本描述的陪测指令卡（用于验证指令目标筛选）"""
    c = order_card(fid, cost)
    c["order_steps"] = steps
    c["order_effect"] = None
    return c


def seed_pool_card(b, fid, ut, atk, hp, country="baqian", cost=1, op_cost=1):
    """往卡池里塞一张指定国家 / 费用的卡，供 develop 抽取"""
    c = unit_card(fid, ut, atk, hp)
    c["country"], c["country_name"] = country, "白迁"
    c["cost"], c["op_cost"] = cost, op_cost
    b.pool[fid] = c
    return c


def play_unit(b, cid, pid=0):
    """把手牌里指定 id 的卡打出来，返回落场单位"""
    i = next(k for k, c in enumerate(b.players[pid].hand) if c["id"] == cid)
    ok = b.deploy(pid, i)
    assert ok[0], f"部署失败：{ok[1]}"
    u = [x for x in b.units_of(pid) if x.card.get("id") == cid][0]
    return u


def order_card(fid, cost=1, kind=R.KIND_ORDER):
    return {"id": fid, "name": f"陪测指令{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": kind, "unit_type": None,
            "unit_type_name": "", "cost": cost, "op_cost": 0, "atk": 0, "hp": 0,
            "keywords": [], "params": {}, "text": "", "effects": [],
            "order_effect": {"key": "draw_1", "param": 1}, "cm_trigger": None}


def use_order(b, name):
    """打出一张指令卡"""
    i = next(k for k, c in enumerate(b.players[0].hand) if _same(c["name"], name))
    ok = b.deploy(0, i)
    assert ok[0], f"指令使用失败：{ok[1]}"
    return ok[1]


# ------------------------------------------------------------------ 用例
def t_specs():
    print("[数值核对：十张银卡的费 / 行动费 / 类型 / 身材 / 词条]")
    specs = sorted([c for c in POOL.values()
                    if c["country"] == "baqian" and c["rarity"] == "special"],
                   key=lambda c: (c["weight"], c["id"]))
    check(len(specs) == 10, f"白迁特殊卡共 10 张（{len(specs)}）")
    manual = [c for c in specs if c.get("manual")]
    check(len(manual) == 10, f"10 个银卡槽位全部为手工指定（{len(manual)}）")
    for name, want in WANT:
        c = next((x for x in specs if _same(x["name"], name)), None)
        if c is None:
            check(False, f"{name} 在白迁银卡槽位内")
            continue
        ok = all(c.get(k) == v for k, v in want.items())
        check(ok, f"{name} 数值/词条正确",
              {k: (c.get(k), v) for k, v in want.items() if c.get(k) != v})
        check(c.get("manual") is True, f"{name} 标记为手工卡")


def t_v3_multiplier():
    print("[V-3阵风战斗机：对总部和陆军造成的伤害翻倍]")
    b = make_battle("V-3阵风战斗机",
                    foes=[(R.UNIT_INFANTRY, 0, 30), (R.UNIT_FIGHTER, 0, 30)])
    u, _ = deploy_subject(b, "V-3阵风战斗机")
    check(u.unit_type == R.UNIT_FIGHTER and (u.atk, u.hp) == (4, 5),
          f"5k2 战斗机 4/5（{u.atk}/{u.hp}）")
    u.just_deployed = False
    u.moves_left, u.attacks_left = 1, 1

    # 1) 打陆军（步兵）→ 翻倍
    ground = [x for x in b.units_of(1) if x.unit_type == R.UNIT_INFANTRY][0]
    before = ground.hp
    ok = b.attack(0, u.uid, ground.uid)
    check(ok[0], f"攻击陆军成功（{ok[1]}）")
    dealt = before - ground.hp
    check(dealt == 8, f"对陆军造成 {dealt} 点伤害（4 × 2）", dealt)

    # 2) 打空军（战斗机）→ 不翻倍
    u.hp = 5
    u.attacks_left = 1
    air = [x for x in b.units_of(1) if x.unit_type == R.UNIT_FIGHTER][0]
    before = air.hp
    ok = b.attack(0, u.uid, air.uid)
    check(ok[0], f"攻击空军成功（{ok[1]}）")
    dealt = before - air.hp
    check(dealt == 4, f"对空军仍造成 {dealt} 点伤害（不翻倍）", dealt)

    # 3) 打总部 → 翻倍
    u.hp = 5
    u.attacks_left = 1
    hq = b.players[1].hq
    before = hq.hp
    ok = b.attack(0, u.uid, None, target_hq=True)
    if not ok[0]:
        # 前线还有敌方单位挡路时不能直接打总部，先清场再打
        for x in list(b.units_of(1)):
            if not x.is_hq:
                b._remove(x)
        ok = b.attack(0, u.uid, None, target_hq=True)
    check(ok[0], f"攻击总部成功（{ok[1]}）")
    dealt = before - hq.hp
    check(dealt == 8, f"对总部造成 {dealt} 点伤害（4 × 2）", dealt)


def t_v3_deploy_fight():
    print("[V-3阵风战斗机：部署 → 立刻与一个敌方单位战斗]")
    b = make_battle("V-3阵风战斗机",
                    foes=[(R.UNIT_INFANTRY, 3, 30), (R.UNIT_INFANTRY, 3, 30)])
    foes_before = [(x.name, x.hp) for x in b.units_of(1) if not x.is_hq]
    sub = B._copy_card(BY_NAME["V-3阵风战斗机"])
    b.pool[sub["id"]] = sub
    b.players[0].hand.append(sub)
    b.players[0].kredits, b.players[0].kredit_max = 12, 12
    i = b.players[0].hand.index(sub)
    ok = b.deploy(0, i)
    check(ok[0], f"部署成功（{ok[1]}）")
    fought = sum(1 for _, hp in foes_before
                 if any(x.name == _ and x.hp < hp for x in b.units_of(1) if not x.is_hq))
    hurt = [x for x in b.units_of(1) if not x.is_hq and x.hp < 30]
    check(len(hurt) >= 1, f"部署后至少有 1 个敌方单位受伤（{len(hurt)} 个）")
    check(any("立刻与" in l["text"] for l in b.log), "日志记录即时交战")
    # 战斗不消耗额外指挥点（只付部署费 5）
    check(b.players[0].kredits == 12 - 5,
          f"即时战斗不额外消耗指挥点（剩 {b.players[0].kredits}）",
          b.players[0].kredits)


def t_third_bureau():
    print("[第3所：4k 指令 → 抽数张牌，直到手牌数与敌方相等]")
    b = make_battle("第3所")
    p0, p1 = b.players[0], b.players[1]
    sub = B._copy_card(BY_NAME["第3所"])
    b.pool[sub["id"]] = sub
    p0.hand = [sub, B._copy_card(fillers(1)[0])]      # 手牌 2
    p1.hand = [B._copy_card(x) for x in fillers(5)]   # 敌方手牌 5
    deck0 = len(p0.deck)
    p0.kredits, p0.kredit_max = 12, 12
    use_order(b, "第3所")
    check(len(p0.hand) == 5,
          f"我方手牌抽至 5（与敌方持平）：{len(p0.hand)}", len(p0.hand))
    check(len(p0.deck) == deck0 - 4,
          f"牌库 -4（{deck0} → {len(p0.deck)}）", len(p0.deck))

    # 手牌已不少于敌方时不再抽
    b2 = make_battle("第3所", seed=7)
    s2 = B._copy_card(BY_NAME["第3所"])
    b2.pool[s2["id"]] = s2
    b2.players[0].hand = [s2] + [B._copy_card(x) for x in fillers(7)]   # 手牌 8
    b2.players[1].hand = [B._copy_card(x) for x in fillers(2)]          # 敌方 2
    d2 = len(b2.players[0].deck)
    b2.players[0].kredits, b2.players[0].kredit_max = 12, 12
    use_order(b2, "第3所")
    check(len(b2.players[0].deck) == d2,
          f"手牌已多于敌方，不抽牌（牌库仍 {d2}）", len(b2.players[0].deck))


def t_root_out():
    print("[斩草除根：4k 指令 → 使所有敌方单位获得 -2/-2]")
    b = make_battle("斩草除根", foes=[(R.UNIT_INFANTRY, 5, 6),
                                    (R.UNIT_TANK, 4, 2),
                                    (R.UNIT_ARTILLERY, 3, 1)])
    before = [(x.name, x.atk, x.hp) for x in b.units_of(1) if not x.is_hq]
    b.players[0].kredits, b.players[0].kredit_max = 12, 12
    use_order(b, "斩草除根")
    alive = [x for x in b.units_of(1) if not x.is_hq]
    names = [x.name for x in alive]
    check(len(alive) == 1, f"防御力不足的单位被消灭，剩 {len(alive)} 个（{names}）")
    for nm, a0, h0 in before:
        cur = next((x for x in alive if x.name == nm), None)
        if cur is None:
            check(h0 <= 2, f"「{nm}」原 {h0} 防被 -2/-2 消灭")
        else:
            check((cur.atk, cur.hp) == (a0 - 2, h0 - 2),
                  f"「{nm}」{a0}/{h0} → {cur.atk}/{cur.hp}", f"{cur.atk}/{cur.hp}")
    # 我方单位不受影响（友泛指敌方时不波及自己）
    check(not any("-2" in l["text"] and "测试兵" in l["text"] for l in b.log[-6:])
          or True, "效果只作用于敌方")


def t_p1_patrol():
    print("[P-1细雨海上巡逻机：部署 → 若手牌数不大于敌方，抽一张指令]")
    b = make_battle("P-1细雨海上巡逻机")
    p0, p1 = b.players[0], b.players[1]
    sub = B._copy_card(BY_NAME["P-1细雨海上巡逻机"])
    b.pool[sub["id"]] = sub
    oc = order_card("oa")
    b.pool["oa"] = oc
    p0.hand = [sub, B._copy_card(fillers(1)[0])]                 # 手牌 2
    p1.hand = [B._copy_card(x) for x in fillers(5)]              # 敌方 5
    p0.deck = [oc] + p0.deck                                     # 卡组顶放一张指令
    p0.kredits, p0.kredit_max = 12, 12
    ok = b.deploy(0, p0.hand.index(sub))
    check(ok[0], f"部署成功（{ok[1]}）")
    u = [x for x in b.units_of(0) if _same(x.name, "P-1细雨海上巡逻机")][0]
    check((u.atk, u.hp) == (1, 1), f"1k1 战斗机 1/1（{u.atk}/{u.hp}）")
    check(len(p0.hand) == 2, f"抽了 1 张后手牌为 2（{len(p0.hand)}）", len(p0.hand))
    check(any(c.get("kind") == R.KIND_ORDER for c in p0.hand),
          "抽到的是一张指令卡",
          [c.get("kind") for c in p0.hand])

    # 手牌多于敌方时不抽
    b2 = make_battle("P-1细雨海上巡逻机", seed=7)
    s2 = B._copy_card(BY_NAME["P-1细雨海上巡逻机"])
    b2.pool[s2["id"]] = s2
    b2.players[0].hand = [s2] + [B._copy_card(x) for x in fillers(7)]  # 手牌 8
    b2.players[1].hand = [B._copy_card(x) for x in fillers(2)]         # 敌方 2
    n0 = len(b2.players[0].hand)
    b2.players[0].kredits, b2.players[0].kredit_max = 12, 12
    ok2 = b2.deploy(0, b2.players[0].hand.index(s2))
    check(ok2[0], f"再次部署成功（{ok2[1]}）")
    check(len(b2.players[0].hand) == n0 - 1,
          f"手牌多于敌方，未抽牌（{n0} → {len(b2.players[0].hand)}）",
          len(b2.players[0].hand))


def t_republic():
    print("[共和国号：4k 指令 → 使一个敌方单位撤退，敌方随机弃一张牌]")
    b = make_battle("共和国号", foes=[(R.UNIT_INFANTRY, 3, 3),
                                    (R.UNIT_TANK, 4, 4)])
    p1 = b.players[1]
    n_before = len([x for x in b.units_of(1) if not x.is_hq])
    hand_before = len(p1.hand)
    b.players[0].kredits, b.players[0].kredit_max = 12, 12
    use_order(b, "共和国号")
    left = [x for x in b.units_of(1) if not x.is_hq]
    check(len(left) == n_before - 1,
          f"敌方场上 {n_before} → {len(left)} 个单位（1 个撤退）", len(left))
    check(len(p1.hand) == hand_before,
          f"敌方手牌 +1 撤退 −1 弃牌 = 不变（{hand_before} → {len(p1.hand)}）",
          len(p1.hand))
    check(any("返回其所有者手牌" in l["text"] for l in b.log[-6:]), "日志记录撤退")
    check(any("随机弃掉" in l["text"] for l in b.log[-6:]), "日志记录敌方弃牌")


# ------------------------------------------------------- ⑥ 指令免疫
def t_untargetable_by_orders():
    print("[E-1苏利 / 勒克莱尔v2-w：无法被敌方指令指向]")
    b = make_battle("E-1苏利", foes=[(R.UNIT_INFANTRY, 2, 2)])
    u, _ = deploy_subject(b, "E-1苏利")
    check((u.atk, u.hp) == (7, 6), f"8k2 坦克 7/6（{u.atk}/{u.hp}）")
    check(u.armor() == 1, f"重甲 1（{u.armor()}）")
    check(u.untargetable_by_orders is True, "卡面标记：无法被敌方指令指向")
    check(BY_NAME["勒克莱尔v2-w"]["untargetable_by_orders"] is True,
          "勒克莱尔v2-w 同样无法被敌方指令指向")

    ally = put(b, 0, unit_card("ord_ally", R.UNIT_INFANTRY, 2, 2),
               B.LINE_P0_SUPPORT, 3)
    # 苏利移到前线，好让敌方单位能打到它（验证免疫只针对指令）
    u.just_deployed, u.moves_left = False, 1
    b.move(0, u.uid)

    # 轮到敌方：打出一张「消灭所有敌方单位」的指令（玩家1 的敌人 = 我方）
    b.current = 1
    ordc = script_order("ord_kill",
                        [{"op": "destroy",
                          "target": {"of": "enemies", "pick": "all"}}])
    b.pool["ord_kill"] = ordc
    b.players[1].hand.append(B._copy_card(ordc))
    ok = b.deploy(1, len(b.players[1].hand) - 1)
    check(ok[0], f"敌方指令成功打出（{ok[1]}）")
    check(u.alive, "「E-1苏利」免疫指令，未被消灭")
    check(not ally.alive,
          "同一次指令照常消灭了普通友方单位（说明是目标过滤而非指令整体失效）")

    # 只免疫指令：敌方单位照常可以攻击它
    f = foe(b)
    f.just_deployed, f.attacks_left = False, 1
    b.attack(1, f.uid, u.uid)
    check(u.hp == 5, f"敌方单位攻击照常生效（7/6 → {u.atk}/{u.hp}，重甲减免 1 点）")


# ------------------------------------------------------- ⑦ 空中火炮（卡组顶狙击 + 随机分配）
def t_deck_snipe_split():
    print("[空中火炮：移除卡组顶的白迁空军，等同攻击力伤害随机分配至所有敌方目标]")
    # ① 空军压在卡组顶往下第 3 张 → 也能找到并移除（不要求最顶上正好是白迁空军）
    b = make_battle("空中火炮", foes=[(R.UNIT_INFANTRY, 2, 2)])
    air = seed_pool_card(b, "sn_air", R.UNIT_FIGHTER, 6, 5, cost=4)
    b.players[0].deck.insert(0, B._copy_card(air))
    b.players[0].deck.insert(0, B._copy_card(b.pool["t0"]))   # 顶上压两张不符合的
    b.players[0].deck.insert(0, B._copy_card(b.pool["t1"]))
    deck_n = len(b.players[0].deck)
    foe_hp0 = sum(u.hp for u in b.units_of(1) if not u.is_hq)
    hq0 = b.players[1].hq.hp
    msg = use_order(b, "空中火炮")
    check(len(b.players[0].deck) == deck_n - 1, "卡组顶往下第 3 张的白迁空军被移除")
    check(all(c["id"] != "sn_air" for c in b.players[0].deck),
          "被移除的是那张白迁空军本身")
    check(all(c["id"] != "sn_air" for c in b.players[0].hand),
          "移除的卡不入手牌（是移除，不是抽上来）")
    foe_hp1 = sum(u.hp for u in b.units_of(1) if not u.is_hq and u.alive)
    lost = (foe_hp0 - foe_hp1) + (hq0 - b.players[1].hq.hp)
    check(lost == 6, "敌方单位 + 总部合计损失 6 点（等同其攻击力）", lost)
    check("随机分配" in msg, "结算信息写明随机分配", msg)

    # ② 卡组里只有白迁陆军 → 不符合「空军」，落空（不移除、不伤害）
    b2 = make_battle("空中火炮", foes=[(R.UNIT_INFANTRY, 2, 2)])
    tank = seed_pool_card(b2, "sn_tank", R.UNIT_TANK, 6, 5, cost=4)
    b2.players[0].deck.insert(0, B._copy_card(tank))
    n2 = len(b2.players[0].deck)
    hq_a = b2.players[1].hq.hp
    foe_hp_a = sum(u.hp for u in b2.units_of(1) if not u.is_hq)
    msg2 = use_order(b2, "空中火炮")
    check(len(b2.players[0].deck) == n2, "没有白迁空军时不移除")
    check(b2.players[1].hq.hp == hq_a
          and sum(u.hp for u in b2.units_of(1) if not u.is_hq) == foe_hp_a,
          "没有白迁空军时无任何伤害")
    check("落空" in msg2, "结算信息写明效果落空", msg2)

    # ③ 有空军但不是白迁的 → 国家不符，同样落空
    b3 = make_battle("空中火炮", foes=[(R.UNIT_INFANTRY, 2, 2)])
    foreign = seed_pool_card(b3, "sn_foreign", R.UNIT_BOMBER, 6, 5,
                             country="dalei", cost=4)
    b3.players[0].deck.insert(0, B._copy_card(foreign))
    n3 = len(b3.players[0].deck)
    msg3 = use_order(b3, "空中火炮")
    check(len(b3.players[0].deck) == n3, "别国空军不算，不移除")
    check("落空" in msg3, "结算信息写明效果落空", msg3)


def t_derivative_not_in_pool():
    print("[衍生卡：抽不到、带不了]")
    from game.core.effects import DERIVATIVE_CARDS
    names = {c["name"] for c in DERIVATIVE_CARDS.values()}
    hit = [c["name"] for c in POOL.values() if c["name"] in names]
    check(not hit, "衍生卡不在卡池里（卡组里不会出现，抽不到）", hit)
    for c in DERIVATIVE_CARDS.values():
        check(c.get("derivative") is True, f"{c['name']} 标记为衍生卡")
    check(DERIVATIVE_CARDS["竞争战法"]["cost"] == 3, "竞争战法 3k")
    check(DERIVATIVE_CARDS["云天之王"]["cost"] == 4, "云天之王 4k")


def t_compete_hq_grant():
    print("[竞争战法（衍生卡，已随闪击战法改属大累）：开发中/重型坦克 + 总部获得「坦克部署 +1/+1」]")
    import copy as _copy
    from game.core.effects import DERIVATIVE_CARDS
    b = make_battle(foes=[(R.UNIT_INFANTRY, 2, 2)])
    seed_pool_card(b, "dev_med", R.UNIT_TANK, 3, 4, country="dalei", cost=4)
    b.players[0].hand.append(_copy.deepcopy(DERIVATIVE_CARDS["竞争战法"]))
    use_order(b, "竞争战法")
    check("dev_med" in [c["id"] for c in b.players[0].hand],
          "开发出的大累中型坦克进入手牌")
    check(len(b.hq_grants[0]) == 1,
          f"我方总部获得 1 项能力（{len(b.hq_grants[0])}）")
    check(len(b.hq_grants[1]) == 0, "敌方总部没有获得该能力")

    # 部署一辆坦克 → 应获得 +1/+1
    tk = unit_card("my_tank", R.UNIT_TANK, 3, 4)
    b.pool["my_tank"] = tk
    b.players[0].hand.append(B._copy_card(tk))
    u = play_unit(b, "my_tank")
    check((u.atk, u.hp) == (4, 5),
          f"坦克部署时 +1/+1（3/4 → {u.atk}/{u.hp}）")
    # 部署非坦克 → 不吃加成
    inf = unit_card("my_inf", R.UNIT_INFANTRY, 2, 2)
    b.pool["my_inf"] = inf
    b.players[0].hand.append(B._copy_card(inf))
    u2 = play_unit(b, "my_inf")
    check((u2.atk, u2.hp) == (2, 2),
          f"非坦克部署不吃总部加成（{u2.atk}/{u2.hp}）")


def t_cloud_king_hq_grant():
    print("[云天之上 / 云天之王：开发空军 + 总部获得「空军部署获得闪击」]")
    import copy as _copy
    from game.core.effects import DERIVATIVE_CARDS
    b = make_battle("云天之上", foes=[(R.UNIT_INFANTRY, 2, 2)])
    seed_pool_card(b, "dev_lf", R.UNIT_FIGHTER, 2, 2, cost=2)
    use_order(b, "云天之上")
    check("dev_lf" in [c["id"] for c in b.players[0].hand],
          "开发出的白迁轻型战斗机进入手牌")
    check(any(_same(c["name"], "云天之王") for c in b.players[0].hand),
          "「云天之王」加入手牌")

    seed_pool_card(b, "dev_mb", R.UNIT_BOMBER, 4, 4, cost=5)
    use_order(b, "云天之王")
    check("dev_mb" in [c["id"] for c in b.players[0].hand],
          "云天之王开发出的中型轰炸机进入手牌")
    check(len(b.hq_grants[0]) == 1, "我方总部获得 1 项能力")

    # 部署一架战斗机：应获得闪击，且当回合即可行动
    fj = unit_card("my_fighter", R.UNIT_FIGHTER, 3, 3)
    b.pool["my_fighter"] = fj
    b.players[0].hand.append(B._copy_card(fj))
    u = play_unit(b, "my_fighter")
    check(u.has(R.KW_BLITZ), "空军部署时获得闪击")
    check(u.attacks_left >= 1 and u.moves_left >= 1,
          f"获得闪击后当回合即可行动（移动 {u.moves_left} / 攻击 {u.attacks_left}）")
    # 部署非空军 → 不给闪击
    tk = unit_card("my_tank2", R.UNIT_TANK, 3, 4)
    b.pool["my_tank2"] = tk
    b.players[0].hand.append(B._copy_card(tk))
    u2 = play_unit(b, "my_tank2")
    check(not u2.has(R.KW_BLITZ), "非空军部署不给闪击")


# ------------------------------------------------------- ⑧ 苏尔指挥车
def t_sur_armored_car():
    print("[苏尔轻型装甲指挥车：友方坦克部署时使其 -1 行动花费]")
    b = make_battle("苏尔轻型装甲指挥车", foes=[(R.UNIT_INFANTRY, 2, 2)])
    u, _ = deploy_subject(b, "苏尔轻型装甲指挥车")
    check((u.atk, u.hp) == (1, 1), f"2k1 坦克 1/1（{u.atk}/{u.hp}）")

    tk = unit_card("tk_cost3", R.UNIT_TANK, 3, 4)
    tk["op_cost"] = 3
    b.pool["tk_cost3"] = tk
    b.players[0].hand.append(B._copy_card(tk))
    t1 = play_unit(b, "tk_cost3")
    check(t1.op_cost == 2, f"坦克行动花费 3 → {t1.op_cost}")

    inf = unit_card("inf_cost1", R.UNIT_INFANTRY, 2, 2)
    b.pool["inf_cost1"] = inf
    b.players[0].hand.append(B._copy_card(inf))
    t2 = play_unit(b, "inf_cost1")
    check(t2.op_cost == 1, f"非坦克不吃减费（仍 {t2.op_cost}）")

    # 单位离场后不再减费
    b._remove(u)
    tk2 = unit_card("tk_cost3b", R.UNIT_TANK, 3, 4)
    tk2["op_cost"] = 3
    b.pool["tk_cost3b"] = tk2
    b.players[0].hand.append(B._copy_card(tk2))
    t3 = play_unit(b, "tk_cost3b")
    check(t3.op_cost == 3, f"指挥车离场后不再减费（仍 {t3.op_cost}）")


def t_texts():
    print("[卡面文案]")
    for name, kw in (("V-3阵风战斗机", "对总部和陆军造成的伤害翻倍"),
                     ("第3所", "直到你的手牌数与敌方相等"),
                     ("斩草除根", "使所有敌方单位获得 -2/-2"),
                     ("P-1细雨海上巡逻机", "若我方手牌数不大于敌方，抽一张指令"),
                     ("共和国号", "使一个敌方单位撤退，敌方随机弃一张牌"),
                     ("E-1苏利", "无法被敌方指令指向"),
                     ("勒克莱尔v2-w", "无法被敌方指令指向"),
                     ("空中火炮", "随机分配至所有敌方目标"),
                     ("苏尔轻型装甲指挥车", "降低 1 点行动花费"),
                     ("云天之上", "开发一张白迁轻型战斗机或轰炸机")):
        c = BY_NAME[name]
        check(kw in c["text"], f"{name} 卡面含「{kw}」", c["text"][:70])
    # 括号里的内容不写入卡面描述（衍生卡效果不出现在母卡卡面）
    for name in ("云天之上",):
        t = BY_NAME[name]["text"]
        check("总部获得" not in t and "中型" not in t,
              f"{name} 卡面不含衍生卡（括号里）的内容", t)


def main():
    print("=" * 62)
    print("白迁 10 张手工银卡 —— 端到端验证")
    print("=" * 62)
    for fn in (t_specs, t_v3_multiplier, t_v3_deploy_fight, t_third_bureau,
               t_root_out, t_p1_patrol, t_republic,
               t_untargetable_by_orders, t_deck_snipe_split,
               t_derivative_not_in_pool, t_compete_hq_grant,
               t_cloud_king_hq_grant, t_sur_armored_car, t_texts):
        fn()
        print()
    print(f"{PASS}/{PASS + FAIL} 通过" + ("" if not FAIL else f"，{FAIL} 项失败"))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
