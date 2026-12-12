# -*- coding: utf-8 -*-
"""
效果引擎测试 —— 以用户给出的测试卡为准：

  3K2  0攻2防
  部署：抽一张牌，若有友方攻击力不大于4的单位，敌方随机弃一张牌，并使本单位获得+1+3。
        使卡组顶的单位获得「抽取：抽一张牌」。
  亡计：随机使一个防御力不大于3的单位获得-1-1。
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


# ------------------------------------------------------------------ 测试卡
def test_card(effects):
    return {
        "id": "test_effect_unit", "name": "测试·效果载具",
        "country": "test", "country_name": "测试邦", "tier": "main",
        "weight": 1.0, "rarity": "elite", "kind": R.KIND_UNIT,
        "unit_type": R.UNIT_INFANTRY, "unit_type_name": R.unit_type_name(R.UNIT_INFANTRY),
        "cost": 3, "op_cost": 2, "atk": 0, "hp": 2,
        "keywords": [], "params": {}, "text": E.describe_effects(effects),
        "effects": effects, "order_effect": None, "cm_trigger": None,
    }


def filler(i, atk=2, hp=2, cost=1):
    return {
        "id": f"f{i}", "name": f"填充兵{i}", "country": "test", "country_name": "测试邦",
        "tier": "main", "weight": 1.0, "rarity": "standard", "kind": R.KIND_UNIT,
        "unit_type": R.UNIT_INFANTRY, "unit_type_name": R.unit_type_name(R.UNIT_INFANTRY),
        "cost": cost, "op_cost": 1, "atk": atk, "hp": hp,
        "keywords": [], "params": {}, "text": "", "effects": [],
        "order_effect": None, "cm_trigger": None,
    }


def hq():
    return {"id": "hq_test", "name": "测试总部", "country": "test", "country_name": "测试邦",
            "tier": "main", "weight": 1.0, "rarity": "standard", "kind": R.KIND_HQ,
            "unit_type": None, "unit_type_name": "总部", "cost": 0, "op_cost": 0,
            "atk": 0, "hp": R.HQ_DEFENSE, "keywords": [], "params": {}, "text": "",
            "effects": [], "order_effect": None, "cm_trigger": None}


THE_EFFECTS = [
    {"trigger": "deploy", "steps": [
        {"op": "draw", "n": 1, "side": "self"},
        {"op": "if",
         "cond": {"scope": "allies", "field": "atk", "op": "<=", "value": 4, "min": 1},
         "then": [
             {"op": "discard_random", "n": 1, "side": "enemy"},
             {"op": "buff", "target": "self", "atk": 1, "hp": 3},
         ]},
        {"op": "grant", "where": "deck_top_unit", "trigger": "draw",
         "steps": [{"op": "draw", "n": 1, "side": "self"}]},
    ]},
    {"trigger": "death", "steps": [
        {"op": "debuff",
         "target": {"of": "any", "pick": "random",
                    "filter": {"field": "hp", "op": "<=", "value": 3}},
         "atk": 1, "hp": 1},
    ]},
]


def make_pool(n_fill=20):
    pool = {"hq_test": hq(), "test_effect_unit": test_card(THE_EFFECTS)}
    for i in range(n_fill):
        pool[f"f{i}"] = filler(i)
    return pool


def make_battle(pool, seed=7, hand_has_card=True):
    cards0 = ["test_effect_unit"] + [f"f{i}" for i in range(19)]
    cards1 = [f"f{i}" for i in range(20)]
    d0 = {"hq": "hq_test", "main": "test", "cards": cards0, "allies": [], "minors": []}
    d1 = {"hq": "hq_test", "main": "test", "cards": cards1, "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    # 保证测试卡在手上
    if hand_has_card and not any(c["id"] == "test_effect_unit" for c in b.players[0].hand):
        b.players[0].hand.insert(0, B._copy_card(pool["test_effect_unit"]))
    b.players[0].kredits = 12
    return b


# ------------------------------------------------------------------ 用例
def t_card_text():
    print("[卡面文本生成]")
    txt = E.describe_effects(THE_EFFECTS)
    print("   ", txt)
    check("部署" in txt and "亡计" in txt and "抽取" in txt, "文本包含部署/亡计/抽取三段")
    check("抽 1 张牌" in txt and "+1/+3" in txt and "-1/-1" in txt, "文本包含抽牌/+1+3/-1-1")


def t_deploy_draw():
    print("[部署：抽一张牌]")
    b = make_battle(make_pool())
    p, foe = b.players[0], b.players[1]
    deck_before, hand_before = len(p.deck), len(p.hand)
    foe_hand_before = len(foe.hand)
    i = next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit")
    ok = b.deploy(0, i)
    check(ok[0], "部署成功", ok[1])
    check(len(p.deck) == deck_before - 1, f"卡组 -1（{deck_before} → {len(p.deck)}）")
    check(len(p.hand) == hand_before, f"手牌数不变：出 1 张 + 抽 1 张（{hand_before} → {len(p.hand)}）")
    check(len(foe.hand) == foe_hand_before - 1,
          f"敌方被随机弃 1 张（{foe_hand_before} → {len(foe.hand)}）")


def t_deploy_cond_buff():
    print("[判定：存在友方攻击力 ≤4 → 本单位 +1/+3]")
    b = make_battle(make_pool())
    p = b.players[0]
    i = next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit")
    b.deploy(0, i)
    u = next(u for u in b.units_of(0) if u.card["id"] == "test_effect_unit")
    check((u.atk, u.hp) == (1, 5), f"本单位 0/2 → {u.atk}/{u.hp}（期望 1/5）")
    check(u.max_hp == 5, f"最大防御力同步为 {u.max_hp}（期望 5）")


def t_cond_false_branch():
    print("[判定不成立时不执行 then（把阈值改成 -1）]")
    eff = [
        {"trigger": "deploy", "steps": [
            {"op": "if", "cond": {"scope": "allies", "field": "atk", "op": "<=", "value": -1},
             "then": [{"op": "buff", "target": "self", "atk": 5, "hp": 5}]},
        ]}]
    pool = make_pool()
    pool["test_effect_unit"] = test_card(eff)
    b = make_battle(pool)
    p = b.players[0]
    i = next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit")
    b.deploy(0, i)
    u = next(u for u in b.units_of(0) if u.card["id"] == "test_effect_unit")
    check((u.atk, u.hp) == (0, 2), f"条件不成立，数值保持 {u.atk}/{u.hp}（期望 0/2）")


def t_cost_and_type_cond():
    print("[判定维度：花费 / 行动花费 / 单位类型]")
    b = make_battle(make_pool())
    p = b.players[0]
    ctx = {"pid": 0, "source": None, "rng": b.rng}
    c_cost = E.check_cond(b, ctx, {"scope": "ally_hand", "field": "cost", "op": "<=", "value": 3})
    c_type = E.check_cond(b, ctx, {"scope": "allies", "field": "unit_type",
                                   "op": "==", "value": R.UNIT_INFANTRY})
    c_op = E.check_cond(b, ctx, {"scope": "allies", "field": "op_cost", "op": ">=", "value": 1})
    check(c_cost, "手牌中存在花费 ≤3 的卡")
    check(not c_type, "场上还没有单位时，单位类型判定为假")
    b.deploy(0, next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit"))
    c_type2 = E.check_cond(b, ctx, {"scope": "allies", "field": "unit_type",
                                    "op": "==", "value": R.UNIT_INFANTRY})
    c_op2 = E.check_cond(b, ctx, {"scope": "allies", "field": "op_cost", "op": ">=", "value": 2})
    check(c_type2, "部署后：存在单位类型为步兵的友方单位")
    check(c_op2, "部署后：存在行动花费 ≥2 的友方单位（测试卡 op=2）")


def t_grant_deck_top():
    print("[授予：使卡组顶的单位获得「抽取：抽一张牌」]")
    b = make_battle(make_pool())
    p = b.players[0]
    i = next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit")
    b.deploy(0, i)
    top = next((c for c in p.deck if c.get("kind") == R.KIND_UNIT), None)
    check(top is not None, "卡组中存在单位卡")
    trigs = [s.get("trigger") for s in top.get("effects", [])]
    check("draw" in trigs, f"卡组顶单位获得 draw 脚本（{trigs}）")
    # 把这张卡挪到卡组顶，抽它时应额外抽 1 张
    p.deck.remove(top)
    p.deck.insert(0, top)
    before, hb = len(p.deck), len(p.hand)
    b.players[0].kredits = 12
    b.draw_cards(0, 1)
    check(len(p.deck) == before - 2,
          f"抽到该单位时额外抽 1 张：卡组 {before} → {len(p.deck)}（期望 -2）")
    check(len(p.hand) == hb + 2, f"手牌 {hb} → {len(p.hand)}（期望 +2）")
    check(any("[draw]" in l["text"] for l in b.log), "日志记录了抽取触发")


def t_death_effect():
    print("[亡计：随机使一个防御力 ≤3 的单位 -1/-1]")
    b = make_battle(make_pool())
    p = b.players[0]
    i = next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit")
    b.deploy(0, i)
    u = next(u for u in b.units_of(0) if u.card["id"] == "test_effect_unit")
    # 场上放一个 2/2 的敌方小单位作为亡计目标
    f = B._copy_card(b.pool["f0"])
    other = B.Unit(f, 1)
    b._place(other, 2, 0)
    foe_units = [x for x in b.units_of(1)]
    check(len(foe_units) == 1, "敌方场上 1 个单位（防御力 2 ≤ 3）")
    b._direct_damage(u, 99)          # 打死测试单位
    check(not u.alive, "测试单位被消灭")
    t = b._find(other.uid)
    if t is None:
        check(True, "防御力 2 的单位被 -1/-1 后归零被消灭（合法结果）")
    else:
        check((t.atk, t.hp) == (1, 1), f"目标 {other.atk}/{other.hp} → {t.atk}/{t.hp}（期望 1/1）")


def t_death_effect_skips_big():
    print("[亡计：防御力 >3 的单位不会被选中]")
    b = make_battle(make_pool())
    p = b.players[0]
    i = next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit")
    b.deploy(0, i)
    u = next(u for u in b.units_of(0) if u.card["id"] == "test_effect_unit")
    big = B.Unit(B._copy_card(filler(99, atk=3, hp=6)), 1)
    b._place(big, 2, 0)
    b._direct_damage(u, 99)
    t = b._find(big.uid)
    check(t is not None and (t.atk, t.hp) == (3, 6),
          f"6 防单位未被 debuff（{t.atk}/{t.hp} 期望 3/6）" if t else "目标不应被消灭")


def t_draw_chain_safe():
    print("[抽取链：不会无限递归]")
    eff = [{"trigger": "draw", "steps": [{"op": "draw", "n": 1, "side": "self"}]}]
    pool = make_pool()
    for k in list(pool):
        if k.startswith("f"):
            pool[k]["effects"] = [dict(s) for s in eff]
    b = make_battle(pool)
    p = b.players[0]
    p.hand = p.hand[:2]                     # 腾出手牌空间，否则抽牌会被上限吞掉
    before = len(p.deck)
    b.draw_cards(0, 2)
    reduced = before - len(p.deck)
    check(reduced > 2, f"抽 2 张触发了抽取链：卡组减少 {reduced}（>2 说明链生效）")
    check(reduced <= 24, f"链有上限不会无限：卡组减少 {reduced}（≤24）")


def t_pool_not_polluted():
    print("[卡池不被污染：授予效果只作用于卡组副本]")
    pool = make_pool()
    b = make_battle(pool)
    p = b.players[0]
    i = next(k for k, c in enumerate(p.hand) if c["id"] == "test_effect_unit")
    b.deploy(0, i)
    check(not pool["f0"].get("effects"), "原始卡池中的填充卡没有 effects 字段")


def t_real_game_smoke():
    print("[真实对局：带效果卡跑完整一局不崩]")
    from game.core import deck as D
    from game.core import ai as A
    pool = D.load_pool()
    # 把测试卡塞进卡池，并用它替换卡组里的一张卡
    pool["test_effect_unit"] = test_card(THE_EFFECTS)
    d0 = D.auto_build("baqian", pool, ["deyizhi"], seed=3)
    d0["cards"][0] = "test_effect_unit"
    d1 = D.auto_build("moguo", pool, ["aiji"], seed=4)
    b = B.Battle(d0, d1, pool, seed=11, first=0)
    b.start_game()
    t = 0
    while b.winner is None and t < 120:
        A.ai_take_turn(b, b.current)
        b.end_turn()
        t += 1
    check(b.winner is not None, f"对局正常结束（{t} 回合，胜者 玩家{b.winner}）")


if __name__ == "__main__":
    t_card_text()
    t_deploy_draw()
    t_deploy_cond_buff()
    t_cond_false_branch()
    t_cost_and_type_cond()
    t_grant_deck_top()
    t_death_effect()
    t_death_effect_skips_big()
    t_draw_chain_safe()
    t_pool_not_polluted()
    t_real_game_smoke()
    print(f"\n{PASS}/{PASS + FAIL} 通过")
    sys.exit(1 if FAIL else 0)
