# -*- coding: utf-8 -*-
"""
伊希维亚 5 张手工精英卡 —— 端到端验证
==================================================
按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    伊希维亚·HMS 伊希海峡号  4k  指令    将 2 张伊希维亚轻型战斗机加入支援阵线，使其获得闪击
    伊希维亚·AUTRA          3k  反制    敌方使用指令时，将其反制。抽一张牌
    伊希维亚·第一空降旅      3k1 步兵 3/5  部署：使一个前线单位撤退，然后若前线没有单位，获得闪击
    伊希维亚·台风4000-AH    4k2 战斗机 闪击 4/4  友方非伊希维亚卡 +2 花费；被敌方指令指向或攻击时抽一张牌
    伊希维亚·前线慰问       4k  指令    使友方总部获得 +6 防御力，抽 2 张牌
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
    ("HMS 伊希海峡号", dict(cost=4, kind=R.KIND_ORDER)),
    ("AUTRA",          dict(cost=3, kind=R.KIND_COUNTER)),
    ("第一空降旅",      dict(cost=3, op_cost=1, unit_type=R.UNIT_INFANTRY,
                          atk=3, hp=5, keywords=[])),
    ("台风4000-AH",    dict(cost=4, op_cost=2, unit_type=R.UNIT_FIGHTER,
                          atk=4, hp=4, keywords=[R.KW_BLITZ])),
    ("前线慰问",        dict(cost=4, kind=R.KIND_ORDER)),
]


def hq_card():
    return POOL["hq_yixiwei"]


def fillers(n=26, atk=3, hp=6):
    """卡组填充：1 费步兵"""
    return [{"id": f"t{i}", "name": f"测试兵{i}",
             "country": "test", "country_name": "测试邦", "tier": "main",
             "weight": 1.0, "rarity": "standard", "kind": R.KIND_UNIT,
             "unit_type": R.UNIT_INFANTRY,
             "unit_type_name": R.unit_type_name(R.UNIT_INFANTRY),
             "cost": 1, "op_cost": 1, "atk": atk, "hp": hp,
             "keywords": [], "params": {}, "text": "", "effects": [],
             "order_effect": None, "cm_trigger": None} for i in range(n)]


def unit_card(fid, ut, atk, hp, name=None, cost=1, country="test"):
    return {"id": fid, "name": name or f"陪测{fid}", "country": country,
            "country_name": "测试邦" if country == "test" else "伊希维亚",
            "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": cost, "op_cost": 1,
            "atk": atk, "hp": hp, "keywords": [], "params": {}, "text": "",
            "effects": [], "order_effect": None, "cm_trigger": None}


def script_order(fid, steps, cost=1, country="test"):
    return {"id": fid, "name": f"陪测指令{fid}", "country": country,
            "country_name": "测试邦" if country == "test" else "伊希维亚",
            "tier": "main", "weight": 1.0,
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
        u.has_ended_turn = False
        u.has_acted_ever = True
    return u


def make_battle(subject=None, allies=None, foes=None, seed=11,
                yixiwei_fighters=True):
    pool = {"hq_yixiwei": dict(hq_card())}
    for f in fillers():
        pool[f["id"]] = f
    if yixiwei_fighters:
        # 供「召唤伊希维亚轻型战斗机」检索用的候选卡（含一张重型做反例）
        for i, (fid, cost) in enumerate([("yxw_f0", 1), ("yxw_f1", 2),
                                         ("yxw_f2", 2), ("yxw_h0", 6)]):
            pool[fid] = unit_card(fid, R.UNIT_FIGHTER, 2, 3,
                                  name=f"伊希维亚战机{i}", cost=cost,
                                  country="yixiwei")
        pool["yxw_b0"] = unit_card("yxw_b0", R.UNIT_BOMBER, 2, 3,
                                   name="伊希维亚轰炸机", cost=2,
                                   country="yixiwei")
    d0 = {"hq": "hq_yixiwei", "main": "yixiwei",
          "cards": [f"t{i}" for i in range(20)], "allies": [], "minors": []}
    d1 = {"hq": "hq_yixiwei", "main": "yixiwei",
          "cards": [f"t{i}" for i in range(24)], "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    for i, spec in enumerate(allies or []):
        ut, a, h = spec
        put(b, 0, unit_card(f"ally{i}", ut, a, h), B.LINE_P0_SUPPORT, i)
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


def foe(b, idx=0):
    return [x for x in b.units_of(1) if not x.is_hq][idx]


def as_turn(b, pid):
    """把行动权交给指定玩家（用于让敌方单位攻击 / 敌方使用指令）"""
    b.current = pid
    b.players[pid].kredits = b.players[pid].kredit_max = 12


def front_units(b):
    return [u for u in b.lines[B.LINE_FRONT] if u and not u.is_hq]


# ------------------------------------------------------------------ ① 数值
def t_specs():
    print("[数值核对：五张精英卡的费 / 行动费 / 类型 / 身材 / 词条]")
    elites = sorted([c for c in POOL.values()
                     if c["country"] == "yixiwei" and c["rarity"] == "elite"],
                    key=lambda c: c["weight"])
    check(len(elites) == 5, f"伊希维亚精英卡 5 张（{len(elites)}）")
    manual = [c for c in elites if c.get("manual")]
    check(len(manual) == 5, f"5 张全部为手工指定（{len(manual)}）")
    for name, want in WANT:
        c = next((x for x in elites if _same(x["name"], name)), None)
        if c is None:
            check(False, f"{name} 在伊希维亚精英槽位内", [x["name"] for x in elites])
            continue
        bad = [f"{k}: {c.get(k)} ≠ {v}" for k, v in want.items() if c.get(k) != v]
        desc = (f"{c['cost']}费 行动{c['op_cost']} {c.get('unit_type_name')}"
                f" {c['atk']}/{c['hp']}") if c["kind"] == R.KIND_UNIT else \
            f"{c['cost']}费 {R.KIND_NAME.get(c['kind'])}"
        check(not bad, f"{name}：{desc}", bad)
    check(BY_NAME["AUTRA"].get("cm_trigger", {}).get("key") == "enemy_order",
          "AUTRA 是「敌方使用指令时」触发的反制")
    hc = BY_NAME["台风4000-AH"].get("hand_cost_aura") or {}
    check(hc.get("cost") == 2 and hc.get("exclude_own_country") is True,
          f"台风4000-AH：友方非本国卡 +2 花费（{hc}）")
    trigs = {e["trigger"] for e in BY_NAME["台风4000-AH"]["effects"]}
    check(trigs == {"targeted_by_order", "attacked"},
          f"台风4000-AH 带「被指令指向 / 被攻击」两个触发器（{trigs}）")


# ------------------------------------------------------------------ ② HMS
def t_hms_summon():
    print("[HMS 伊希海峡号：召唤 2 张伊希维亚轻型战斗机并授予闪击]")
    b = make_battle("HMS 伊希海峡号")
    mine0 = len([x for x in b.units_of(0) if not x.is_hq])
    deck0 = len(b.players[0].deck)
    hand0 = len(b.players[0].hand)
    use_order(b, "HMS 伊希海峡号")
    new = [x for x in b.units_of(0) if not x.is_hq]
    check(len(new) - mine0 == 2, f"支援阵线多了 2 个单位（{len(new) - mine0}）")
    check(all(u.line == B.LINE_P0_SUPPORT for u in new), "都放在我方支援阵线")
    check(all(u.card.get("country") == "yixiwei" for u in new),
          f"都是伊希维亚卡（{[u.card.get('country') for u in new]}）")
    check(all(u.card.get("unit_type") == R.UNIT_FIGHTER for u in new),
          "都是战斗机")
    check(all(u.card.get("cost", 99) <= 2 for u in new),
          f"都是轻型（费用 ≤2：{[u.card.get('cost') for u in new]}）")
    check(all(u.has(R.KW_BLITZ) for u in new), "都获得了「闪击」")
    check(all(u.moves_left > 0 and u.attacks_left > 0 for u in new),
          f"闪击生效：当回合即可行动（{[(u.moves_left, u.attacks_left) for u in new]}）")
    check(len(b.players[0].deck) == deck0, "不经卡组：卡组张数不变")
    check(len(b.players[0].hand) == hand0 - 1, "只消耗打出去的那张指令")

    # 反例：轰炸机不会被召唤；重型战斗机也不会
    b2 = make_battle("HMS 伊希海峡号")
    for i in range(6):
        use_order(b2, "HMS 伊希海峡号")
        b2.players[0].hand.append(B._copy_card(BY_NAME["HMS 伊希海峡号"]))
        b2.players[0].kredits = 12
    got = [x for x in b2.units_of(0) if not x.is_hq]
    check(all(u.card["unit_type"] == R.UNIT_FIGHTER for u in got),
          "反复召唤也只出战斗机（不会出轰炸机）")
    check(all(u.card["cost"] <= 2 for u in got),
          f"反复召唤也只出轻型（{[u.card['cost'] for u in got]}）")


# ------------------------------------------------------------------ ③ AUTRA
def t_autra_counter():
    print("[AUTRA：敌方使用指令时将其反制，并抽一张牌]")
    b = make_battle("AUTRA")
    i = next(k for k, c in enumerate(b.players[0].hand)
             if _same(c["name"], "AUTRA"))
    ok = b.activate_counter(0, i)
    check(ok[0], f"反制激活成功（{ok[1]}）")
    check(len(b.players[0].counters) == 1, "己方反制区有 1 张反制")

    # 敌方打出一张指令（应被抵消）
    ordc = script_order("ord_x", [{"op": "damage", "value": 3,
                                   "target": {"of": "enemies", "pick": "all"}}])
    b.pool["ord_x"] = ordc
    b.players[1].hand.append(B._copy_card(ordc))
    as_turn(b, 1)
    h0 = len(b.players[0].hand)
    res = b.deploy(1, len(b.players[1].hand) - 1)
    check("被反制" in res[1], f"敌方指令被反制抵消（{res[1]}）")
    check(len(b.players[0].hand) == h0 + 1,
          f"反制触发后我方抽 1 张牌（{h0} → {len(b.players[0].hand)}）")
    check(len(b.players[0].counters) == 0, "反制已消耗")

    # 敌方继续使用指令：反制已用完，不再抵消
    b.players[1].hand.append(B._copy_card(ordc))
    h1 = len(b.players[0].hand)
    res2 = b.deploy(1, len(b.players[1].hand) - 1)
    check("被反制" not in res2[1], f"反制已用完，第二张指令正常结算（{res2[1]}）")
    check(len(b.players[0].hand) == h1, "不再抽牌")


# ------------------------------------------------------------------ ④ 第一空降旅
def t_airborne_retreat_empty():
    print("[第一空降旅：使一个前线单位撤退；前线空了则获得闪击]")
    b = make_battle("第一空降旅", foes=[(R.UNIT_INFANTRY, 2, 2)])
    f = foe(b)
    check(len(front_units(b)) == 1, "前线只有 1 个敌方单位")
    eh0 = len(b.players[1].hand)
    u, _ = deploy_subject(b, "第一空降旅")
    check((u.atk, u.hp) == (3, 5), f"身材 3/5（{u.atk}/{u.hp}）")
    check(not f.alive, "该前线单位撤退（离开战场）")
    check(len(b.players[1].hand) == eh0 + 1, "回到了其所有者手牌")
    check(len(front_units(b)) == 0, "前线已空")
    check(u.has(R.KW_BLITZ), "前线没有单位 → 获得「闪击」")
    check(u.moves_left > 0 and u.attacks_left > 0,
          f"闪击生效：部署当回合即可行动（{u.moves_left}/{u.attacks_left}）")


def t_airborne_retreat_not_empty():
    print("[第一空降旅：前线仍有单位时不获得闪击]")
    b = make_battle("第一空降旅",
                    foes=[(R.UNIT_INFANTRY, 2, 2), (R.UNIT_INFANTRY, 2, 2)])
    check(len(front_units(b)) == 2, "前线有 2 个敌方单位")
    u, _ = deploy_subject(b, "第一空降旅")
    check(len(front_units(b)) == 1, "撤退了 1 个，前线还剩 1 个")
    check(not u.has(R.KW_BLITZ), "前线仍有单位 → 不获得闪击")
    check(u.attacks_left == 0, "无闪击：部署当回合不能行动")


# ------------------------------------------------------------------ ⑤ 台风
def t_typhoon_blitz_and_cost():
    print("[台风4000-AH：闪击 + 友方非伊希维亚卡 +2 花费]")
    b = make_battle("台风4000-AH")
    u, _ = deploy_subject(b, "台风4000-AH")
    check((u.atk, u.hp) == (4, 4), f"身材 4/4（{u.atk}/{u.hp}）")
    check(u.has(R.KW_BLITZ), "自带闪击")
    check(u.moves_left > 0 and u.attacks_left > 0, "闪击：当回合即可行动")

    # 手牌花费光环
    other = B._copy_card(unit_card("hand_other", R.UNIT_INFANTRY, 2, 2, cost=3))
    own = B._copy_card(BY_NAME["第一空降旅"])          # 伊希维亚卡
    check(b.hand_cost_bonus(0, other) == 2,
          f"非伊希维亚卡 +2 花费（{b.hand_cost_bonus(0, other)}）")
    check(b.hand_cost_bonus(0, own) == 0,
          f"伊希维亚本国卡不受影响（{b.hand_cost_bonus(0, own)}）")
    check(b.eff_cost(0, other) == 5, f"3 费卡实际需 5 点（{b.eff_cost(0, other)}）")
    check(b.eff_cost(0, own) == own["cost"], "本国卡花费照旧")

    # 真的打不出去：指挥点只有 4
    b.players[0].hand.append(other)
    b.players[0].kredits = 4
    ok = b.deploy(0, len(b.players[0].hand) - 1)
    check(not ok[0] and "指挥点不足" in ok[1], f"4 点指挥点打不出 5 费卡（{ok[1]}）")
    b.players[0].kredits = 5
    ok = b.deploy(0, len(b.players[0].hand) - 1)
    check(ok[0], f"5 点指挥点可以打出（{ok[1]}）")

    # 台风离场后加成消失
    b._remove(u)
    check(b.hand_cost_bonus(0, other) == 0, "台风离场后 +2 花费失效")


def t_typhoon_targeted_by_order():
    print("[台风4000-AH：被敌方指令指向时抽一张牌]")
    b = make_battle("台风4000-AH")
    u, _ = deploy_subject(b, "台风4000-AH")
    u.just_deployed = False
    ordc = script_order("ord_hit", [{"op": "damage", "value": 1,
                                     "target": {"of": "enemies", "pick": "all"}}])
    b.pool["ord_hit"] = ordc
    b.players[1].hand.append(B._copy_card(ordc))
    as_turn(b, 1)
    h0 = len(b.players[0].hand)
    res = b.deploy(1, len(b.players[1].hand) - 1)
    check("造成 1 点伤害" in res[1] or "1 点伤害" in res[1],
          f"敌方指令正常结算（{res[1]}）")
    check(len(b.players[0].hand) == h0 + 1,
          f"被敌方指令指向 → 抽 1 张牌（{h0} → {len(b.players[0].hand)}）")

    # 己方指令指向自己不触发（写的是「敌方指令」）
    h1 = len(b.players[0].hand)
    my_ord = script_order("ord_self", [{"op": "buff", "atk": 1, "hp": 0,
                                        "target": {"of": "allies", "pick": "all"}}])
    b.pool["ord_self"] = my_ord
    b.players[0].hand.append(B._copy_card(my_ord))
    b.current = 0
    b.players[0].kredits = 12
    b.deploy(0, len(b.players[0].hand) - 1)
    check(len(b.players[0].hand) == h1, "己方指令指向自己不触发")


def t_typhoon_attacked():
    print("[台风4000-AH：被攻击时抽一张牌]")
    # 前线单位只打相邻阵线 → 敌方步兵站在前线，打我方支援阵线上的台风
    b = make_battle("台风4000-AH", foes=[(R.UNIT_INFANTRY, 3, 9)])
    u, _ = deploy_subject(b, "台风4000-AH")
    u.just_deployed = False
    check(u.line == B.LINE_P0_SUPPORT, "台风部署在我方支援阵线")
    f = foe(b)
    as_turn(b, 1)
    h0 = len(b.players[0].hand)
    res = b.attack(1, f.uid, u.uid)
    check(res[0], f"敌方单位攻击台风（{res[1]}）")
    check(len(b.players[0].hand) == h0 + 1,
          f"被攻击 → 抽 1 张牌（{h0} → {len(b.players[0].hand)}）")
    check(u.hp == 1, f"照常吃反击外的伤害（4-3={u.hp}）")


# ------------------------------------------------------------------ ⑥ 前线慰问
def t_frontline_visit():
    print("[前线慰问：友方总部 +6 防御力，抽 2 张牌]")
    b = make_battle("前线慰问")
    hq = b.players[0].hq
    hp0, max0 = hq.hp, hq.max_hp
    h0 = len(b.players[0].hand)
    use_order(b, "前线慰问")
    check(hq.hp == hp0 + 6, f"总部防御力 {hp0} → {hq.hp}")
    check(hq.max_hp == max0 + 6, f"总部防御上限同步 +6（{max0} → {hq.max_hp}）")
    check(b.players[1].hq.hp == 20, "敌方总部不受影响")
    check(len(b.players[0].hand) == h0 - 1 + 2,
          f"抽 2 张牌（{h0} → {len(b.players[0].hand)}，含消耗掉的 1 张）")


# ------------------------------------------------------------------ ⑦ 文案
def t_texts():
    print("[卡面文案]")
    for name, kw in (("HMS 伊希海峡号", "将 2 张伊希维亚轻型战斗机加入支援阵线"),
                     ("AUTRA", "敌方使用指令时"),
                     ("第一空降旅", "若前线没有单位"),
                     ("台风4000-AH", "友方非伊希维亚卡获得 +2 花费"),
                     ("台风4000-AH", "被敌方指令指向或攻击时，抽一张牌"),
                     ("前线慰问", "使友方总部获得 +6 防御力")):
        c = BY_NAME[name]
        check(kw in c["text"], f"{name} 卡面含「{kw}」", c["text"][:90])


def t_trigger_names():
    print("[新增触发器中文名]")
    check(E.TRIGGER_CN.get("attacked") == "本单位被攻击时",
          f"attacked → {E.TRIGGER_CN.get('attacked')}")
    check(E.TRIGGER_CN.get("targeted_by_order") == "本单位被敌方指令指向时",
          f"targeted_by_order → {E.TRIGGER_CN.get('targeted_by_order')}")
    s = E.describe_step({"op": "summon", "n": 2, "country": "yixiwei",
                         "unit_types": [R.UNIT_FIGHTER],
                         "weight_classes": ["light"], "line": "support",
                         "keywords": [R.KW_BLITZ]})
    check("轻型战斗机" in s and "支援阵线" in s and "闪击" in s,
          f"summon 描述可读：{s}")
    c = E.describe_cond({"unit_count": True, "line": "front",
                         "op": "==", "value": 0})
    check("前线" in c and "没有单位" in c, f"条件描述可读：{c}")


if __name__ == "__main__":
    print("伊希维亚 5 张手工精英卡 —— 端到端验证")
    print("=" * 62)
    for fn in (t_specs, t_hms_summon, t_autra_counter,
               t_airborne_retreat_empty, t_airborne_retreat_not_empty,
               t_typhoon_blitz_and_cost, t_typhoon_targeted_by_order,
               t_typhoon_attacked, t_frontline_visit, t_texts,
               t_trigger_names):
        fn()
        print()
    print(f"通过 {PASS} / 失败 {FAIL}")
    sys.exit(1 if FAIL else 0)
