# -*- coding: utf-8 -*-
"""
【战斗】术语测试 —— 定义：同时互打，仅无视【词条】与【单位类型】，效果照常。

对照规则（rules.FIGHT_TERM）：
  1. 双方同时互相造成伤害，先各自扣血再统一判定死亡
  2. 不受词条影响：伏击不先手、冲击照吃反击、烟幕可被拉入战斗、重甲不减伤、动员不减身材
  3. 不受单位类型影响：火炮 / 轰炸机 / 直升机照吃反击，轰炸机拦截无效，邻线限制无效
  4. 效果照常生效：光环伤害加成、damage_mul 倍率、attack / attack_kill / death 脚本；
     亡计是效果触发词（不是词条），战斗里被消灭也照常触发
"""

import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import rules as R          # noqa: E402
from game.core import effects as E        # noqa: E402
from game.core import battle as B         # noqa: E402

PASS = FAIL = 0


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


# ------------------------------------------------------------------ 脚手架
def card(cid, atk, hp, utype=R.UNIT_INFANTRY, **kw):
    c = {
        "id": cid, "name": cid, "country": "test", "country_name": "测试邦",
        "tier": "main", "weight": 1.0, "rarity": "standard", "kind": R.KIND_UNIT,
        "unit_type": utype, "unit_type_name": R.unit_type_name(utype),
        "cost": 1, "op_cost": 1, "atk": atk, "hp": hp,
        "keywords": [], "params": {}, "text": "", "effects": [],
        "order_effect": None, "cm_trigger": None,
    }
    c.update(kw)
    return c


def hq():
    return {"id": "hq_test", "name": "测试总部", "country": "test", "country_name": "测试邦",
            "tier": "main", "weight": 1.0, "rarity": "standard", "kind": R.KIND_HQ,
            "unit_type": None, "unit_type_name": "总部", "cost": 0, "op_cost": 0,
            "atk": 0, "hp": R.HQ_DEFENSE, "keywords": [], "params": {}, "text": "",
            "effects": [], "order_effect": None, "cm_trigger": None}


def battle(pool):
    d = {"hq": "hq_test", "main": "test", "cards": ["f0"] * 20, "allies": [], "minors": []}
    b = B.Battle(d, d, pool, seed=3, first=0)
    b.start_game()
    return b


def put(b, c, owner, line=B.LINE_FRONT, slot=0):
    u = B.Unit(c, owner)
    b._place(u, line, slot)
    return u


def pool(*cards):
    # f0 必须存在：卡组里的牌不在卡池中会被过滤，导致卡组为空、抽牌测试失效
    p = {"hq_test": hq(), "f0": card("f0", 1, 1)}
    for c in cards:
        p[c["id"]] = c
    return p


# ------------------------------------------------------------------ 用例
def t_basic():
    print("[基础：5/5 战斗 3/4]")
    b = battle(pool())
    a = put(b, card("A", 5, 5), 0, slot=0)
    d = put(b, card("D", 3, 4), 1, slot=1)
    b.pure_combat(a, d)
    check(a.hp == 2, f"攻击者受 3 点伤害（5→{a.hp}）")
    check(not d.alive, f"防守者受 5 点伤害被消灭（4→{d.hp}）")
    check(b.lines[B.LINE_FRONT][1] is None, "死亡单位已离场")


def t_simultaneous():
    print("[同时结算：先死者仍打出伤害]")
    b = battle(pool())
    a = put(b, card("A", 3, 1), 0, slot=0)
    d = put(b, card("D", 9, 9), 1, slot=1)
    b.pure_combat(a, d)
    check(not a.alive, "攻击力 3 防御 1 的单位被消灭")
    check(d.hp == 6, f"同时打出 3 点伤害（9→{d.hp}）")


def t_ambush_ignored():
    print("[无视词条：伏击不先手]")
    b = battle(pool())
    a = put(b, card("A", 5, 5), 0, slot=0)
    d = put(b, card("D", 3, 4, keywords=[R.KW_AMBUSH]), 1, slot=1)
    b.pure_combat(a, d)
    check(a.hp == 2, f"伏击未先手，攻击者仅受 3（5→{a.hp}）")
    check(not d.alive, "防守者照常受 5 点伤害")


def t_shock_ignored():
    print("[无视词条：冲击照吃反击]")
    b = battle(pool())
    a = put(b, card("A", 5, 5, keywords=[R.KW_SHOCK]), 0, slot=0)
    d = put(b, card("D", 3, 6), 1, slot=1)
    b.pure_combat(a, d)
    check(a.hp == 2, f"冲击无效，攻击者仍受 3（5→{a.hp}）")
    check(d.hp == 1, f"防守者受 5（6→{d.hp}）")


def t_armor_ignored():
    print("[无视词条：重甲不减伤]")
    b = battle(pool())
    a = put(b, card("A", 5, 5), 0, slot=0)
    d = put(b, card("D", 3, 6, keywords=[R.KW_ARMOR],
                    params={R.KW_ARMOR: 3}), 1, slot=1)
    b.pure_combat(a, d)
    check(d.hp == 1, f"重甲 3 未减伤，防守者受满 5（6→{d.hp}）")


def t_smoke_targetable():
    print("[无视词条：烟幕单位可被拉入战斗]")
    b = battle(pool())
    a = put(b, card("A", 4, 4), 0, slot=0)
    d = put(b, card("D", 2, 3, keywords=[R.KW_SMOKE]), 1, slot=1)
    check(d.smokescreen_active, "烟幕生效中（常规攻击无法选中）")
    b.force_combat(a, d)
    check(d.hp == -1, f"烟幕未阻挡战斗，受 4 点伤害（3→{d.hp}）")
    check(a.hp == 2, f"烟幕方也照常还手 2（4→{a.hp}）")


def t_artillery_takes_counter():
    print("[无视单位类型：火炮照吃反击]")
    b = battle(pool())
    a = put(b, card("A", 4, 4, utype=R.UNIT_ARTILLERY), 0, slot=0)
    d = put(b, card("D", 3, 5), 1, slot=1)
    b.pure_combat(a, d)
    check(a.hp == 1, f"火炮的「不受反击」在战斗中无效（4→{a.hp}）")


def t_bomber_takes_counter():
    print("[无视单位类型：轰炸机照吃反击 / 拦截无效]")
    b = battle(pool())
    a = put(b, card("A", 4, 4, utype=R.UNIT_BOMBER), 0, slot=0)
    d = put(b, card("D", 3, 5), 1, slot=1)
    f = put(b, card("F", 2, 2, utype=R.UNIT_FIGHTER), 1, slot=2)
    b.pure_combat(a, d)
    check(a.hp == 1, f"轰炸机的反击免疫无效（4→{a.hp}）")
    check(f.hp == 2, "同阵线战斗机未产生拦截效果")


def t_helicopter_line_limit():
    print("[无视单位类型：邻线限制无效]")
    b = battle(pool())
    a = put(b, card("A", 4, 4, utype=R.UNIT_HELICOPTER), 0,
            line=B.LINE_P0_SUPPORT, slot=0)
    d = put(b, card("D", 3, 5), 1, line=B.LINE_P1_SUPPORT, slot=0)
    b.pure_combat(a, d)
    check(d.hp == 1, f"跨两条阵线仍可战斗（5→{d.hp}）")
    check(a.hp == 1, f"直升机照吃反击（4→{a.hp}）")


def t_damage_mul_applies():
    print("[效果照常：伤害倍率参与]")
    b = battle(pool())
    a = put(b, card("A", 5, 5, damage_mul={"mul": 2, "vs": ["ground"]}), 0, slot=0)
    d = put(b, card("D", 0, 12), 1, slot=1)
    b.pure_combat(a, d)
    check(d.hp == 2, f"×2 倍率生效，造成 10（12→{d.hp}）")


def t_aura_bonus_applies():
    print("[效果照常：光环伤害加成参与]")
    b = battle(pool())
    src = put(b, card("A", 5, 5), 0, slot=0)
    put(b, card("BUF", 1, 3, aura={"scope": "allies", "damage_bonus": 3}), 0,
        line=B.LINE_P0_SUPPORT, slot=1)
    d = put(b, card("D", 0, 12), 1, slot=1)
    check(b.aura_dmg_bonus(src) == 3, "光环伤害加成为 +3")
    b.pure_combat(src, d)
    check(d.hp == 4, f"+3 伤害加成生效，造成 8（12→{d.hp}）")


def t_buff_still_counts():
    print("[面板修正仍计入：+2 攻击力生效]")
    b = battle(pool())
    a = put(b, card("A", 5, 5), 0, slot=0)
    put(b, card("BUF", 1, 3, aura={"scope": "allies", "atk": 2}), 0,
        line=B.LINE_P0_SUPPORT, slot=1)
    d = put(b, card("D", 0, 10), 1, slot=1)
    check(a.eff_atk == 7, f"面板攻击力 5→{a.eff_atk}")
    b.pure_combat(a, d)
    check(d.hp == 3, f"按面板 7 点造成伤害（10→{d.hp}）")


def t_script_trigger():
    print("[效果照常：攻击 / 击杀 / 亡计脚本照常触发]")
    fx_attack = [{"trigger": "attack", "steps": [{"op": "draw", "n": 1}]}]
    fx_kill = [{"trigger": "attack_kill", "steps": [{"op": "draw", "n": 1}]}]
    fx_death = [{"trigger": "death", "steps": [{"op": "draw", "n": 1}]}]
    b = battle(pool())
    a = put(b, card("A", 5, 5, effects=fx_attack + fx_kill), 0, slot=0)
    d = put(b, card("D", 0, 1, effects=fx_death), 1, slot=1)
    h0 = len(b.players[0].hand)
    h1 = len(b.players[1].hand)
    b.pure_combat(a, d)
    check(len(b.players[0].hand) == h0 + 2,
          f"触发「攻击时」+「消灭后」各抽 1（{h0}→{len(b.players[0].hand)}）")
    check(len(b.players[1].hand) == h1 + 1,
          f"触发防守方「被消灭时」抽 1（{h1}→{len(b.players[1].hand)}）")
    check(not d.alive, "防守者被正常消灭")


def t_death_script_when_attacker_dies():
    print("[效果照常：攻击方战死也触发其亡计脚本]")
    fx_death = [{"trigger": "death", "steps": [{"op": "draw", "n": 1}]}]
    b = battle(pool())
    a = put(b, card("A", 1, 1, effects=fx_death), 0, slot=0)
    d = put(b, card("D", 9, 9), 1, slot=1)
    h0 = len(b.players[0].hand)
    b.pure_combat(a, d)
    check(not a.alive, "攻击方被消灭")
    check(len(b.players[0].hand) == h0 + 1, "攻击方 death 脚本照常触发")
    check(d.hp == 8, f"同时打出 1 点伤害（9→{d.hp}）")


def t_death_ability_in_combat():
    print("[效果照常：亡计是触发词不是词条，战斗里被消灭照常触发]")
    fx_death = [{"trigger": "death",
                 "steps": [{"op": "damage", "value": 1,
                            "target": {"of": "enemies", "pick": "random"}}]}]
    b = battle(pool())
    a = put(b, card("A", 5, 9), 0, slot=0)
    d = put(b, card("D", 0, 1, effects=fx_death), 1, slot=1)
    witness = put(b, card("W", 1, 4), 0, line=B.LINE_P0_SUPPORT, slot=1)
    b.pure_combat(a, d)
    check(not d.alive, "带亡计的单位被消灭")
    check(witness.hp == 3, f"亡计照常触发，敌方旁观单位吃 1 点（4→{witness.hp}）")
    check("亡计" in " ".join(x["text"] for x in b.log),
          "战斗日志里出现亡计结算")


def t_fight_op_end_to_end():
    print("[端到端：部署「与一个敌方单位战斗」]")
    cid = "FIGHTER"
    fx = [{"trigger": "deploy",
           "steps": [{"op": "fight", "target": {"of": "enemies"}}]}]
    c = card(cid, 5, 5, effects=fx)
    p = pool(c, card("D", 3, 4))
    b = battle(p)
    # 敌方先放一个单位到前线
    d = put(b, B._copy_card(p["D"]), 1, slot=1)
    a = put(b, B._copy_card(p[cid]), 0, slot=0)
    b.players[0].kredits = 12
    res = E.fire(b, 0, "deploy", source=a)
    joined = any("战斗" in r for r in res)
    check(joined, f"效果文案含「战斗」：{res}")
    check(a.hp == 2, f"攻击者受 3（5→{a.hp}）")
    check(d.hp <= 0 and not d.alive, "防守者受 5 被消灭")


def t_rule_text():
    print("[规则文本]")
    t = R.FIGHT_TERM
    check(t["name"] == "战斗" and t["short"] == "纯互打", "术语名 / 简称")
    txt = " ".join(t["points"])
    check("不受【词条】影响" in txt, "明确只豁免词条")
    check("不受【单位类型】影响" in txt, "明确只豁免单位类型")
    check("【效果】照常生效" in txt, "明确效果照常生效")
    check("不是关键词" in (t.get("note") or ""), "注明不是关键词")


if __name__ == "__main__":
    t_basic()
    t_simultaneous()
    t_ambush_ignored()
    t_shock_ignored()
    t_armor_ignored()
    t_smoke_targetable()
    t_artillery_takes_counter()
    t_bomber_takes_counter()
    t_helicopter_line_limit()
    t_damage_mul_applies()
    t_aura_bonus_applies()
    t_buff_still_counts()
    t_script_trigger()
    t_death_script_when_attacker_dies()
    t_death_ability_in_combat()
    t_fight_op_end_to_end()
    t_rule_text()
    print(f"\n通过 {PASS} / 失败 {FAIL}")
    sys.exit(1 if FAIL else 0)
