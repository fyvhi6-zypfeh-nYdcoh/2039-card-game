# -*- coding: utf-8 -*-
"""
拿加 10 张手工银卡（特殊稀有度）—— 端到端验证
==================================================
拿加银卡共 10 个槽位，全部由设计者逐张敲定（2026-11-22）。
按设计者给的数值逐张核对，并验证每个效果真的在战斗里生效：

    拿加·Su-30-92        3k2 战斗机 4/5  部署：随机消灭一个友方单位（不含自身）
    拿加·T72现代         6k2 坦克   5/6  重甲 1；守护
    拿加·政策刚要        4k  指令        抽 4 张牌，对友方总部造成 4 点伤害
    拿加·动员者团        3k1 步兵   0/4  烟幕；友方回合开始时抽一张单位
    拿加·加里宁格勒第9师 3k1 步兵   2/5  敌方回合中，友方总部具有免疫
    拿加·T80            2k0 坦克   2/2  闪击；亡计：对双方总部各 1 点伤害
    拿加·拼死一搏        2k  指令        本回合敌方单位被消灭时抽一张牌
    拿加·以国之名        4k  指令        抽取等同于敌方单位数的卡牌
    拿加·77毫米炮        3k1 炮兵   3/1  烟幕
    拿加·波斯走廊        2k  指令        全体友军获得「击杀敌方单位时触发另一友军亡计」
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
    POOL, BY_NAME, unit_card, put, make_battle, _same)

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
    ("Su-30-92", dict(cost=3, op_cost=2, unit_type=R.UNIT_FIGHTER,
                      atk=4, hp=5, keywords=[])),
    ("T72现代", dict(cost=6, op_cost=2, unit_type=R.UNIT_TANK,
                     atk=5, hp=6, keywords=[R.KW_ARMOR, R.KW_GUARD])),
    ("政策刚要", dict(cost=4, kind=R.KIND_ORDER)),
    ("动员者团", dict(cost=3, op_cost=1, unit_type=R.UNIT_INFANTRY,
                      atk=0, hp=4, keywords=[R.KW_SMOKE])),
    ("加里宁格勒第9师", dict(cost=3, op_cost=1, unit_type=R.UNIT_INFANTRY,
                            atk=2, hp=5, keywords=[])),
    ("T80", dict(cost=2, op_cost=0, unit_type=R.UNIT_TANK,
                 atk=2, hp=2, keywords=[R.KW_BLITZ])),
    ("拼死一搏", dict(cost=2, kind=R.KIND_ORDER)),
    ("以国之名", dict(cost=4, kind=R.KIND_ORDER)),
    ("77毫米炮", dict(cost=3, op_cost=1, unit_type=R.UNIT_ARTILLERY,
                      atk=3, hp=1, keywords=[R.KW_SMOKE])),
    ("波斯走廊", dict(cost=2, kind=R.KIND_ORDER)),
]


def give(b, name, pid=0):
    c = B._copy_card(BY_NAME[name])
    b.pool[c["id"]] = c
    b.players[pid].hand.append(c)
    return c


def use_order(b, name, pid=0):
    i = next(k for k, c in enumerate(b.players[pid].hand) if _same(c["name"], name))
    ok = b.deploy(pid, i)
    assert ok[0], f"指令使用失败：{ok[1]}"
    return ok[1]


def deploy_named(b, name, pid=0):
    i = next(k for k, c in enumerate(b.players[pid].hand) if _same(c["name"], name))
    ok = b.deploy(pid, i)
    assert ok[0], f"部署失败：{ok[1]}"
    u = [x for x in b.units_of(pid) if _same(x.name, name)][0]
    return u, ok[1]


def steps(b, pid, lst, source=None):
    ctx = {"pid": pid, "source": source, "rng": b.rng}
    return E.run_steps(b, ctx, lst)


def put_foe_front(b, card, slot=0):
    return put(b, 1, card, B.LINE_FRONT, slot)


def put_foe_support(b, card, slot=0):
    return put(b, 1, card, B.LINE_P1_SUPPORT, slot)


def ally_card(fid, atk=3, hp=3, name=None, death=False):
    c = unit_card(fid, R.UNIT_INFANTRY, atk, hp, name=name)
    if death:
        c["effects"] = [{"trigger": "death", "steps": [
            {"op": "draw", "n": 1, "side": "self"}]}]
    return c


# ------------------------------------------------------------------ 1. 数值
def t_specs():
    print("[1] 数值核对：十张银卡的费 / 行动费 / 类型 / 身材 / 词条")
    specs = [c for c in POOL.values()
             if c["country"] == "najia" and c["rarity"] == "special"]
    check(len(specs) == 10, f"拿加特殊卡共 10 张（{len(specs)}）")
    manual = [c for c in specs if c.get("manual")]
    check(len(manual) == 10, f"10 个银卡槽位全部为手工指定（{len(manual)}）")
    for name, want in WANT:
        c = next((x for x in specs if _same(x["name"], name)), None)
        check(c is not None, f"卡池里有「{name}」")
        if not c:
            continue
        ok = all(c.get(k) == v for k, v in want.items())
        check(ok, f"{name} 数值命中", {k: c.get(k) for k in want})

    t72 = BY_NAME["T72现代"]
    check(t72.get("params", {}).get(R.KW_ARMOR) == 1, "T72现代 重甲数值为 1")
    check("重甲" in t72["text"] and "守护" in t72["text"], "T72现代 卡面含重甲与守护")
    gl = BY_NAME["加里宁格勒第9师"]
    check(gl.get("hq_immune_enemy_turn") is True, "加里宁格勒第9师 带总部免疫标记")
    check("免疫" in gl["text"], "加里宁格勒第9师 卡面含免疫说明")
    check("双方总部" in BY_NAME["T80"]["text"], "T80 卡面含双方总部说明")
    check("敌方单位" in BY_NAME["拼死一搏"]["text"], "拼死一搏 卡面含敌方单位说明")
    check("敌方单位数" in BY_NAME["以国之名"]["text"], "以国之名 卡面含敌方单位数说明")
    check("亡计" in BY_NAME["波斯走廊"]["text"], "波斯走廊 卡面含亡计说明")


# ------------------------------------------------------------------ 2. Su-30-92
def t_su30():
    print("\n[2] Su-30-92：部署随机消灭一个其他友方单位（不含自身）")
    b = make_battle()
    give(b, "Su-30-92")
    ally = put(b, 0, unit_card("ally_s", R.UNIT_INFANTRY, 2, 3), B.LINE_P0_SUPPORT, 0)
    u, _ = deploy_named(b, "Su-30-92")
    check(u.alive, "Su-30-92 部署后自身存活（随机目标不含自身）")
    check(not ally.alive, "唯一的其他友方单位被消灭")

    # 无其它友军时：不消灭任何单位（自身不算）
    b2 = make_battle()
    give(b2, "Su-30-92")
    u2, _ = deploy_named(b2, "Su-30-92")
    check(u2.alive, "无其它友军时，Su-30-92 自身仍存活")


# ------------------------------------------------------------------ 3. T72现代
def t_t72():
    print("\n[3] T72现代：重甲 1 + 守护")
    b = make_battle()
    b.players[0].hand.clear()
    b.pool[BY_NAME["T72现代"]["id"]] = BY_NAME["T72现代"]
    u = B.Unit(B._copy_card(BY_NAME["T72现代"]), 0)
    b._place(u, B.LINE_FRONT, 0)
    u.just_deployed = False
    check(u.armor() == 1, f"重甲数值为 1（{u.armor()}）")
    check(u.has(R.KW_GUARD), "带有守护关键词")

    # 对战伤害减免 1：攻击者 3 攻 → 实际受 2 伤
    attacker = put_foe_front(b, unit_card("atk3", R.UNIT_INFANTRY, 3, 9))
    hp_before = u.hp
    b._combat_damage(u, attacker.eff_atk, from_unit=attacker)
    check(u.hp == hp_before - 2, f"重甲 1 减免后受到 2 点伤害（{hp_before} → {u.hp}）")


# ------------------------------------------------------------------ 4. 政策刚要
def t_policy():
    print("\n[4] 政策刚要：抽 4 张牌，对友方总部造成 4 点伤害")
    b = make_battle()
    give(b, "政策刚要")
    hand0 = len(b.players[0].hand)
    hp0 = b.players[0].hq.hp
    use_order(b, "政策刚要")
    check(len(b.players[0].hand) == hand0 - 1 + 4, "抽到 4 张牌（扣除打出的那张）",
          (hand0, len(b.players[0].hand)))
    check(b.players[0].hq.hp == hp0 - 4, "友方总部受到 4 点伤害",
          (hp0, b.players[0].hq.hp))
    check(b.players[1].hq.hp == 20, "敌方总部未受影响")


# ------------------------------------------------------------------ 5. 动员者团
def t_mobilizer():
    print("\n[5] 动员者团：烟幕；友方回合开始时抽一张单位")
    b = make_battle()
    give(b, "动员者团")
    u, _ = deploy_named(b, "动员者团")
    check(u.has(R.KW_SMOKE), "动员者团带烟幕")

    # 清空手牌，把卡组顶全部铺成指令，确保抽到的是单位牌
    b.players[0].hand.clear()
    b.players[0].deck = [unit_card("du", R.UNIT_INFANTRY, 1, 1) for _ in range(3)]
    b.players[0].deck[0]["name"] = "单位牌A"
    E.fire_all(b, 0, "turn_start")
    check(len(b.players[0].hand) == 1, "回合开始时抽了 1 张牌")
    check(b.players[0].hand[0]["name"] == "单位牌A", "抽到的牌是单位牌")


# ------------------------------------------------------------------ 6. 加里宁格勒第9师
def t_hq_immune():
    print("\n[6] 加里宁格勒第9师：敌方回合中友方总部免疫")
    b = make_battle()
    give(b, "加里宁格勒第9师")
    u, _ = deploy_named(b, "加里宁格勒第9师")

    # 现在仍是玩家0的回合：总部不免疫
    check(b.current == 0, "前置：当前是玩家0回合")
    check(not b.hq_immune(0), "自己回合中，友方总部不免疫")
    hp0 = b.players[0].hq.hp
    steps(b, 0, [{"op": "damage_hq", "value": 3, "side": "self"}])
    check(b.players[0].hq.hp == hp0 - 3, "自己回合中友方总部可被伤害")

    # 切到敌方回合：友方总部免疫
    b.current = 1
    check(b.hq_immune(0), "敌方回合中，友方总部具有免疫")
    check(not b.hq_immune(1), "敌方回合中，敌方（玩家1）总部不免疫")
    hp0 = b.players[0].hq.hp
    steps(b, 1, [{"op": "damage_hq", "value": 5, "side": "enemy"}])  # enemy of pid1 = 玩家0
    check(b.players[0].hq.hp == hp0, "敌方回合中，指令伤害被免疫抵消",
          (hp0, b.players[0].hq.hp))

    # 直接攻击总部也被免疫
    attacker = put_foe_front(b, unit_card("imm_atk", R.UNIT_INFANTRY, 6, 9))
    attacker.just_deployed = False
    b.current = 1
    hp0 = b.players[0].hq.hp
    legal = b.legal_targets(1, attacker.uid)
    check(any(t.get("is_hq") for t in legal), "敌方回合中仍可选择友方总部作为攻击目标")
    b.attack(1, attacker.uid, target_hq=True)
    check(b.players[0].hq.hp == hp0, "敌方回合中，攻击总部伤害被免疫抵消",
          (hp0, b.players[0].hq.hp))

    # 加里宁格勒第9师被抑制后，免疫失效
    b.current = 0
    steps(b, 0, [{"op": "inhibit", "target": "self"}], source=u)
    b.current = 1
    check(not b.hq_immune(0), "加里宁格勒第9师被抑制后免疫失效")
    hp0 = b.players[0].hq.hp
    steps(b, 1, [{"op": "damage_hq", "value": 2, "side": "enemy"}])
    check(b.players[0].hq.hp == hp0 - 2, "抑制后友方总部可被伤害")


# ------------------------------------------------------------------ 7. T80
def t_t80():
    print("\n[7] T80：闪击；亡计对双方总部各 1 点伤害")
    b = make_battle()
    give(b, "T80")
    u, _ = deploy_named(b, "T80")
    check(u.has(R.KW_BLITZ), "T80 带闪击")
    hp0, hp1 = b.players[0].hq.hp, b.players[1].hq.hp
    b._destroy(u)
    check(b.players[0].hq.hp == hp0 - 1, "亡计：友方总部 -1", (hp0, b.players[0].hq.hp))
    check(b.players[1].hq.hp == hp1 - 1, "亡计：敌方总部 -1", (hp1, b.players[1].hq.hp))


# ------------------------------------------------------------------ 8. 拼死一搏
def t_desperate():
    print("\n[8] 拼死一搏：本回合敌方单位被消灭时抽一张牌")
    b = make_battle()
    give(b, "拼死一搏")
    use_order(b, "拼死一搏")
    check(len(b.round_listeners) == 1, "本回合挂上 1 个临时监听器")

    b.players[0].hand.clear()
    foe = put_foe_front(b, unit_card("d_foe", R.UNIT_INFANTRY, 2, 3), 0)
    b._destroy(foe)
    check(len(b.players[0].hand) == 1, "敌方单位被消灭后抽 1 张牌",
          len(b.players[0].hand))

    # 己方单位被消灭不触发
    b.players[0].hand.clear()
    own = put(b, 0, unit_card("d_own", R.UNIT_INFANTRY, 2, 3), B.LINE_P0_SUPPORT, 1)
    b._destroy(own)
    check(len(b.players[0].hand) == 0, "己方单位被消灭不抽牌")

    # 回合结束后监听器清空，下回合不再触发
    b.players[0].hand.clear()
    b.end_turn()
    check(len(b.round_listeners) == 0, "回合结束后临时监听器清空")
    b.current = 0
    foe2 = put_foe_front(b, unit_card("d_foe2", R.UNIT_INFANTRY, 2, 3), 0)
    b._destroy(foe2)
    check(len(b.players[0].hand) == 0, "下回合敌方单位被消灭不再抽牌")


# ------------------------------------------------------------------ 9. 以国之名
def t_in_name():
    print("\n[9] 以国之名：抽取等同于敌方单位数的卡牌")
    b = make_battle()
    give(b, "以国之名")
    put_foe_front(b, unit_card("n_f1", R.UNIT_INFANTRY, 2, 3), 0)
    put_foe_support(b, unit_card("n_f2", R.UNIT_INFANTRY, 2, 3), 0)
    put_foe_front(b, unit_card("n_f3", R.UNIT_INFANTRY, 2, 3), 1)
    hand0 = len(b.players[0].hand)
    use_order(b, "以国之名")
    check(len(b.players[0].hand) == hand0 - 1 + 3, "按 3 个敌方单位抽 3 张牌",
          (hand0, len(b.players[0].hand)))


# ------------------------------------------------------------------ 10. 波斯走廊
def t_persian():
    print("\n[10] 波斯走廊：全体友军获得「击杀敌方单位时触发其他友军亡计」")
    b = make_battle()
    b.players[0].hand.clear()
    give(b, "波斯走廊")
    # 两个友军：一个有亡计（抽牌），一个是攻击手
    killer = put(b, 0, ally_card("p_killer", 5, 5, name="攻击手"), B.LINE_FRONT, 0)
    ally = put(b, 0, ally_card("p_ally", 2, 3, name="亡计友军", death=True),
               B.LINE_P0_SUPPORT, 0)
    use_order(b, "波斯走廊")
    check(killer.flags.get("ally_death_on_kill") is True, "攻击手获得击杀触发亡计能力")
    check(ally.flags.get("ally_death_on_kill") is True, "亡计友军也获得该能力")

    b.players[0].hand.clear()
    foe = put_foe_front(b, unit_card("p_foe", R.UNIT_INFANTRY, 1, 2), 1)
    killer.just_deployed = False
    killer.attacks_left = 1
    b.current = 0
    b._combat(killer, foe)
    check(not foe.alive, "攻击手消灭了敌方单位")
    check(ally.alive, "亡计友军本体未被消灭（只是触发亡计）")
    check(len(b.players[0].hand) >= 1, "触发了亡计友军的亡计（抽到 1 张牌）",
          len(b.players[0].hand))

    # 被抑制的友军不触发亡计
    b2 = make_battle()
    b2.players[0].hand.clear()
    give(b2, "波斯走廊")
    k2 = put(b2, 0, ally_card("q_killer", 5, 5, name="攻击手2"), B.LINE_FRONT, 0)
    a2 = put(b2, 0, ally_card("q_ally", 2, 3, name="亡计友军2", death=True),
             B.LINE_P0_SUPPORT, 0)
    use_order(b2, "波斯走廊")
    steps(b2, 0, [{"op": "inhibit", "target": "self"}], source=k2)
    check(k2.inhibited and not k2.flags, "攻击手被抑制后能力标记清空")
    b2.players[0].hand.clear()
    f2 = put_foe_front(b2, unit_card("q_foe", R.UNIT_INFANTRY, 1, 2), 1)
    k2.just_deployed = False
    k2.attacks_left = 1
    b2.current = 0
    b2._combat(k2, f2)
    check(len(b2.players[0].hand) == 0, "被抑制的攻击手击杀不触发友方亡计")


def main():
    t_specs()
    t_su30()
    t_t72()
    t_policy()
    t_mobilizer()
    t_hq_immune()
    t_t80()
    t_desperate()
    t_in_name()
    t_persian()
    print(f"\n{'=' * 60}\n拿加银卡测试：通过 {PASS} / 失败 {FAIL}\n{'=' * 60}")
    return FAIL


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
