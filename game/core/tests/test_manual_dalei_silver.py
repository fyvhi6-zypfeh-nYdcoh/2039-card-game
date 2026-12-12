# -*- coding: utf-8 -*-
"""
大累 10 张手工银卡（特殊稀有度）—— 端到端验证
==================================================
大累银卡共 10 个槽位，全部由设计者逐张敲定（2026-11-13），
自动生成的卡被全部挤出。按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    大累·暴风雨前的宁静   4k  指令        所有友方单位 +3/+1，然后立即结束回合
    大累·闪击战法         1k  指令        开发一张大累轻型坦克；
                                          将一张「竞争战法」加入手牌
    大累·Q207-a           5k2 战斗机 5/5  友方回合中，具有免疫
    大累·第二步兵团       4k2 步兵 5/6    守护；亡计：抽一张牌
    大累·第33空降连       3k1 步兵 3/4    闪击 冲击；攻击并消灭敌方单位时，
                                          召集一张本单位复制并将其抑制
    大累·必要侦查         3k  指令        召集两个「第83侦察营」
    大累·第83侦察营       1k1 步兵 1/2    本单位受伤时，抽一张牌
    大累·圣弗朗西斯科第五海军陆战队 1k0 步兵 1/1  亡计：抽一张单位牌
    大累·虎王4型D         8k3 坦克 7/7    闪击；本单位攻击敌方总部时，行动花费 +1
    大累·梅福券           1k  指令        下个友方回合开始时，获得 10 个指挥点，
                                          对友方总部造成 5 点伤害
"""

import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import battle as B           # noqa: E402
from game.core import rules as R            # noqa: E402
from game.core import effects as E          # noqa: E402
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
    ("暴风雨前的宁静", dict(cost=4, kind=R.KIND_ORDER)),
    ("闪击战法",       dict(cost=1, kind=R.KIND_ORDER)),
    ("Q207-a",         dict(cost=5, op_cost=2, unit_type=R.UNIT_FIGHTER,
                            atk=5, hp=5, keywords=[])),
    ("第二步兵团",     dict(cost=4, op_cost=2, unit_type=R.UNIT_INFANTRY,
                            atk=5, hp=6, keywords=[R.KW_GUARD])),
    ("第33空降连",     dict(cost=3, op_cost=1, unit_type=R.UNIT_INFANTRY,
                            atk=3, hp=4, keywords=[R.KW_BLITZ, R.KW_SHOCK])),
    ("必要侦查",       dict(cost=3, kind=R.KIND_ORDER)),
    ("第83侦察营",     dict(cost=1, op_cost=1, unit_type=R.UNIT_INFANTRY,
                            atk=1, hp=2, keywords=[])),
    ("圣弗朗西斯科第五海军陆战队",
                      dict(cost=1, op_cost=0, unit_type=R.UNIT_INFANTRY,
                           atk=1, hp=1, keywords=[])),
    ("虎王4型D",       dict(cost=8, op_cost=3, unit_type=R.UNIT_TANK,
                            atk=7, hp=7, keywords=[R.KW_BLITZ])),
    ("梅福券",         dict(cost=1, kind=R.KIND_ORDER)),
]


def dalei_unit(fid, atk, hp, name, ut=R.UNIT_INFANTRY):
    c = unit_card(fid, ut, atk, hp, name=name)
    c["country"], c["country_name"] = "dalei", "大累"
    return c


def pool_inject(b, name):
    """把一张卡池卡塞进本局卡池（供「召集」「卡组顶」一类效果检索）"""
    c = B._copy_card(BY_NAME[name])
    b.pool[c["id"]] = c
    return c


def give(b, name, pid=0):
    """塞进卡池并放进手牌"""
    c = pool_inject(b, name)
    b.players[pid].hand.append(c)
    return c


def use_order(b, name, pid=0):
    i = next(k for k, c in enumerate(b.players[pid].hand) if _same(c["name"], name))
    ok = b.deploy(pid, i)
    assert ok[0], f"指令使用失败：{ok[1]}"
    return ok[1]


def use_order_ret(b, name, pid=0):
    i = next(k for k, c in enumerate(b.players[pid].hand) if _same(c["name"], name))
    return b.deploy(pid, i)


# ------------------------------------------------------------------ 1. 数值
def t_specs():
    print("[1] 数值核对：十张银卡的费 / 行动费 / 类型 / 身材 / 词条")
    specs = [c for c in POOL.values()
             if c["country"] == "dalei" and c["rarity"] == "special"]
    check(len(specs) == 10, f"大累特殊卡共 10 张（{len(specs)}）")
    manual = [c for c in specs if c.get("manual")]
    check(len(manual) == 10, f"10 个银卡槽位全部为手工指定（{len(manual)}）")
    for name, want in WANT:
        c = next((x for x in specs if _same(x["name"], name)), None)
        check(c is not None, f"卡池里有「{name}」")
        if not c:
            continue
        ok = all(c.get(k) == v for k, v in want.items())
        check(ok, f"{name} 数值命中 {want}",
              {k: c.get(k) for k in want})
    check("结束回合" in BY_NAME["暴风雨前的宁静"]["text"],
          "暴风雨前的宁静 卡面含「结束回合」")
    check("大累轻型坦克" in BY_NAME["闪击战法"]["text"],
          "闪击战法 卡面含「大累轻型坦克」")
    check("免疫" in BY_NAME["Q207-a"]["text"], "Q207-a 卡面含「免疫」")
    check("并将其抑制" in BY_NAME["第33空降连"]["text"],
          "第33空降连 卡面含「并将其抑制」")
    check("10 个指挥点" in BY_NAME["梅福券"]["text"], "梅福券 卡面含「10 个指挥点」")


# ------------------------------------------------------------------ 2. 暴风雨前的宁静
def t_calm():
    print("\n[2] 暴风雨前的宁静：全体 +3/+1，然后立即结束回合")
    b = make_battle(allies=[(R.UNIT_INFANTRY, 2, 3), (R.UNIT_TANK, 1, 2)])
    give(b, "暴风雨前的宁静")
    u1 = [x for x in b.units_of(0) if x.atk == 2][0]
    u2 = [x for x in b.units_of(0) if x.atk == 1][0]
    a1, h1 = u1.atk, u1.hp
    a2, h2 = u2.atk, u2.hp
    ok, msg = use_order_ret(b, "暴风雨前的宁静")
    check(ok, "指令使用成功", msg)
    check(u1.atk == a1 + 3 and u1.hp == h1 + 1, "友方单位1 获得 +3/+1",
          (u1.atk, u1.hp))
    check(u2.atk == a2 + 3 and u2.hp == h2 + 1, "友方单位2 获得 +3/+1",
          (u2.atk, u2.hp))
    check(b.current == 1, "回合立即交给了对手（玩家1）", b.current)
    check(any(("立即结束" in x["text"]) for x in b.log),
          "日志记录了「立即结束回合」")


# ------------------------------------------------------------------ 3. 闪击战法
def t_baqian_develop():
    print("\n[3] 闪击战法：开发一张大累轻型坦克，并将「竞争战法」加入手牌")
    b = make_battle(foes=[(R.UNIT_INFANTRY, 2, 2)])
    light = unit_card("dev_light", R.UNIT_TANK, 2, 3)
    light["country"], light["cost"] = "dalei", 2
    b.pool["dev_light"] = light
    heavy = unit_card("dev_heavy", R.UNIT_TANK, 6, 8)
    heavy["country"], heavy["cost"] = "dalei", 7
    b.pool["dev_heavy"] = heavy
    give(b, "闪击战法")
    deck0 = len(b.players[0].deck)
    ok, msg = use_order_ret(b, "闪击战法")
    check(ok, "指令使用成功", msg)
    ids = [c["id"] for c in b.players[0].hand]
    check("dev_light" in ids, "开发出的大累轻型坦克进入手牌", ids)
    check("dev_heavy" not in ids, "重型坦克不在开发范围（只要轻型）")
    check(len(b.players[0].deck) == deck0,
          f"开发不动卡组（与抽牌无关，卡组仍 {len(b.players[0].deck)}）")
    check(any(_same(c["name"], "竞争战法") for c in b.players[0].hand),
          "「竞争战法」加入手牌")

    # 卡池里没有大累轻型坦克 → 开发落空（但「竞争战法」照样加入手牌）
    b2 = make_battle(seed=5)
    give(b2, "闪击战法")
    ok2, msg2 = use_order_ret(b2, "闪击战法")
    check(ok2, "没有可开发的卡时指令仍可用", msg2)
    check("落空" in msg2, "结算信息写明开发落空", msg2)
    check(any(_same(c["name"], "竞争战法") for c in b2.players[0].hand),
          "开发落空时「竞争战法」仍加入手牌")


# ------------------------------------------------------------------ 4. Q207-a
def t_q207():
    print("\n[4] Q207-a：友方回合中具有免疫，对手回合不免疫")
    b = make_battle()
    q = put(b, 0, BY_NAME["Q207-a"], B.LINE_FRONT, 0)
    check(not q.has(R.KW_IMMUNE), "还没到自己的回合开始，暂无免疫")
    E.fire(b, 0, "turn_start", source=q)      # 己方回合开始
    check(q.has(R.KW_IMMUNE), "友方回合开始 → 获得免疫")
    hp0 = q.hp
    b._direct_damage(q, 4)
    check(q.hp == hp0, "友方回合中受伤：免疫抵消", q.hp)
    b.end_turn()                              # 交给对手 → 临时免疫到期
    check(not q.has(R.KW_IMMUNE), "对手回合中不免疫（临时词条到期）")
    b._direct_damage(q, 2)
    check(q.hp == hp0 - 2, "对手回合受伤照常掉血", q.hp)
    b.end_turn()                              # 回到玩家0 的回合开始
    b.end_turn()                              # 玩家0 回合结束……
    # 上面两次 end_turn 后轮到玩家1；再切回来触发玩家0 的回合开始
    b.end_turn()
    check(q.has(R.KW_IMMUNE), "下个友方回合开始时重新获得免疫")


# ------------------------------------------------------------------ 5. 第二步兵团
def t_second_regiment():
    print("\n[5] 第二步兵团：守护；亡计抽一张牌")
    b = make_battle()
    g = put(b, 0, BY_NAME["第二步兵团"], B.LINE_P0_SUPPORT, 0)
    check(g.has(R.KW_GUARD), "具有守护")
    h = len(b.players[0].hand)
    b._destroy(g)
    check(len(b.players[0].hand) == h + 1, "亡计：抽一张牌")


# ------------------------------------------------------------------ 6. 第33空降连
def t_para33():
    print("\n[6] 第33空降连：攻击击杀后召集本单位复制并将其抑制")
    b = make_battle()
    pool_inject(b, "第33空降连")       # 召集要从本局卡池里找到这张卡
    p = put(b, 0, BY_NAME["第33空降连"], B.LINE_FRONT, 0)
    weak = put(b, 1, unit_card("pw1", R.UNIT_INFANTRY, 0, 1), B.LINE_P1_SUPPORT, 0)
    check(p.has(R.KW_BLITZ) and p.has(R.KW_SHOCK), "具有闪击和冲击")
    ok = b.attack(0, p.uid, weak.uid)
    check(ok[0], "攻击执行成功", ok[1])
    check(not weak.alive, "敌方单位被消灭")
    check(p.alive, "冲击不吃反击，本体存活")
    copies = [x for x in b.units_of(0) if _same(x.name, "第33空降连") and x is not p]
    check(len(copies) == 1, "召集了一张本单位复制进支援阵线", len(copies))
    if copies:
        c = copies[0]
        check(c.line == B.LINE_P0_SUPPORT, "复制落在支援阵线", c.line)
        check(c.inhibited, "复制被抑制")
        check(c.atk == 3 and c.hp == 4 and c.op_cost == 1,
              "复制数值回卡面（3/4，行动费 1）", (c.atk, c.hp, c.op_cost))
        check(not c.has(R.KW_BLITZ) and not c.has(R.KW_SHOCK),
              "卡面词条也失去（官方：抑制＝失去所有关键词和能力）")
        # 被抑制的复制：击杀脚本停摆，不再召集
        weak2 = put(b, 1, unit_card("pw2", R.UNIT_INFANTRY, 0, 1),
                    B.LINE_P1_SUPPORT, 1)
        E.fire(b, 0, "attack_kill", source=c, extra={"killed": weak2})
        n_after = len([x for x in b.units_of(0)
                       if _same(x.name, "第33空降连")])
        check(n_after == 2, "被抑制的复制击杀后不再召集（脚本停摆）", n_after)
    # 只消灭敌方「单位」才触发：打总部不触发
    b2 = make_battle()
    pool_inject(b2, "第33空降连")
    p2 = put(b2, 0, BY_NAME["第33空降连"], B.LINE_FRONT, 0)
    n0 = len([x for x in b2.units_of(0) if _same(x.name, "第33空降连")])
    ok2 = b2.attack(0, p2.uid, target_hq=True)
    check(ok2[0], "攻击敌方总部成功", ok2[1])
    n1 = len([x for x in b2.units_of(0) if _same(x.name, "第33空降连")])
    check(n1 == n0, "攻击总部不触发召集（须消灭敌方单位）", (n0, n1))


# ------------------------------------------------------------------ 7. 必要侦查
def t_recon_order():
    print("\n[7] 必要侦查：召集两个「第83侦察营」")
    b = make_battle()
    pool_inject(b, "第83侦察营")
    give(b, "必要侦查")
    use_order(b, "必要侦查")
    scouts = [x for x in b.units_of(0) if _same(x.name, "第83侦察营")]
    check(len(scouts) == 2, "召集了两个第83侦察营", len(scouts))
    if len(scouts) == 2:
        check(all(x.line == B.LINE_P0_SUPPORT for x in scouts),
              "都落在支援阵线")
        check(all(x.atk == 1 and x.hp == 2 for x in scouts), "数值为卡面 1/2")


# ------------------------------------------------------------------ 8. 第83侦察营
def t_recon_battalion():
    print("\n[8] 第83侦察营：本单位受伤时抽一张牌")
    b = make_battle()
    s = put(b, 0, BY_NAME["第83侦察营"], B.LINE_FRONT, 0)
    h = len(b.players[0].hand)
    b._direct_damage(s, 1)
    check(s.hp == 1 and s.alive, "受 1 伤存活")
    check(len(b.players[0].hand) == h + 1, "受伤时抽了一张牌")
    b._direct_damage(s, 1)
    check(not s.alive, "再受 1 伤被消灭")
    check(len(b.players[0].hand) == h + 1, "被消灭的那次伤害不再抽牌")


# ------------------------------------------------------------------ 9. 圣弗朗西斯科第五海军陆战队
def t_marines():
    print("\n[9] 圣弗朗西斯科第五海军陆战队：亡计抽一张单位牌")
    b = make_battle()
    m = put(b, 0, BY_NAME["圣弗朗西斯科第五海军陆战队"], B.LINE_FRONT, 0)
    h0 = len(b.players[0].hand)
    b._destroy(m)
    check(len(b.players[0].hand) == h0 + 1, "亡计抽到一张牌")
    if len(b.players[0].hand) > h0:
        got = b.players[0].hand[-1]
        check(got.get("kind") == R.KIND_UNIT, "抽到的是单位牌", got.get("kind"))


# ------------------------------------------------------------------ 10. 虎王4型D
def t_tiger():
    print("\n[10] 虎王4型D：攻击敌方总部 → 行动花费 +1")
    b = make_battle()
    t = put(b, 0, BY_NAME["虎王4型D"], B.LINE_FRONT, 0)
    check(t.has(R.KW_BLITZ), "具有闪击")
    foe_hq = b.players[1].hq
    hq0 = foe_hq.hp
    ok = b.attack(0, t.uid, target_hq=True)
    check(ok[0], "攻击敌方总部成功", ok[1])
    check(foe_hq.hp == hq0 - 7, "总部受到 7 点伤害", (hq0, foe_hq.hp))
    check(t.op_cost == 4, "攻击总部后行动花费 3→4", t.op_cost)
    # 攻击敌方单位不触发
    b2 = make_battle()
    t2 = put(b2, 0, BY_NAME["虎王4型D"], B.LINE_FRONT, 0)
    f = put(b2, 1, unit_card("tf1", R.UNIT_INFANTRY, 1, 8), B.LINE_P1_SUPPORT, 0)
    ok2 = b2.attack(0, t2.uid, f.uid)
    check(ok2[0], "攻击敌方单位成功", ok2[1])
    check(t2.op_cost == 3, "攻击单位不涨行动费", t2.op_cost)


# ------------------------------------------------------------------ 11. 梅福券
def t_voucher():
    print("\n[11] 梅福券：下个友方回合开始时 +10 指挥点、己方总部 -5")
    b = make_battle()
    give(b, "梅福券")
    use_order(b, "梅福券")
    check(len(b.delayed) == 1 and b.delayed[0]["side"] == 0,
          "打出后挂起一个延迟效果", b.delayed)
    hq_hp = b.players[0].hq.hp
    b.end_turn()           # 玩家0 回合结束 → 玩家1
    check(b.delayed and b.delayed[0]["side"] == 0, "对手回合中尚未生效")
    b.end_turn()           # 玩家1 回合结束 → 玩家0 回合开始 → 延迟生效
    p0 = b.players[0]
    check(p0.kredits == p0.kredit_max + 10,
          "回合开始恢复指挥点后 +10（不被覆盖）", (p0.kredits, p0.kredit_max))
    check(b.players[0].hq.hp == hq_hp - 5, "友方总部受到 5 点伤害",
          (hq_hp, b.players[0].hq.hp))
    check(b.delayed == [], "延迟效果一次性结清")
    # 再过一回合不再触发
    b.end_turn()
    b.end_turn()
    check(p0.kredits == p0.kredit_max or b.current == 1,
          "下个回合不再额外 +10（指挥点已按回合正常恢复）")


# ------------------------------------------------------------------ 主流程
if __name__ == "__main__":
    t_specs()
    t_calm()
    t_baqian_develop()
    t_q207()
    t_second_regiment()
    t_para33()
    t_recon_order()
    t_recon_battalion()
    t_marines()
    t_tiger()
    t_voucher()
    print(f"\n===== 大累银卡测试：通过 {PASS} / 失败 {FAIL} =====")
    sys.exit(1 if FAIL else 0)
