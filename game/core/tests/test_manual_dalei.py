# -*- coding: utf-8 -*-
"""
大累 5 张手工精英卡 —— 端到端验证
==================================================
按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    大累·豹2A5         9k3 坦克 重甲2 9/8    攻击时获得 -1 重甲；部署：抑制所有具有守护的单位
    大累·雷霆破晓      2k  指令              对所有敌方单位造成 2 点伤害，友方失去一个指挥点槽
    大累·闪电征服      2k  指令              使友方所有单位获得免疫和闪击，直到回合结束
    大累·D287          3k1 战斗机 1/3        部署：抽 2 张花费为 1 的单位
    大累·F-35-D-2040   4k2 战斗机 伏击 3/4    若未受伤，具有 +2 攻击力和奋战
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
    ("豹2A5",         dict(cost=9, op_cost=3, unit_type=R.UNIT_TANK,
                          atk=9, hp=8, keywords=[R.KW_ARMOR])),
    ("雷霆破晓",      dict(cost=2, kind=R.KIND_ORDER)),
    ("闪电征服",      dict(cost=2, kind=R.KIND_ORDER)),
    ("D287",         dict(cost=3, op_cost=1, unit_type=R.UNIT_FIGHTER,
                          atk=1, hp=3, keywords=[])),
    ("F-35-D-2040",  dict(cost=4, op_cost=2, unit_type=R.UNIT_FIGHTER,
                          atk=3, hp=4, keywords=[R.KW_AMBUSH])),
]


def hq_card():
    return POOL["hq_dalei"]


def fillers(n=24, atk=3, hp=6):
    """卡组填充：1 费步兵（D287 的检索目标）"""
    out = []
    for i in range(n):
        out.append({"id": f"t{i}", "name": f"测试兵{i}",
                    "country": "test", "country_name": "测试邦", "tier": "main",
                    "weight": 1.0, "rarity": "standard", "kind": R.KIND_UNIT,
                    "unit_type": R.UNIT_INFANTRY,
                    "unit_type_name": R.unit_type_name(R.UNIT_INFANTRY),
                    "cost": 1, "op_cost": 1, "atk": atk, "hp": hp,
                    "keywords": [], "params": {}, "text": "", "effects": [],
                    "order_effect": None, "cm_trigger": None})
    return out


def unit_card(fid, ut, atk, hp, name=None, cost=1):
    return {"id": fid, "name": name or f"陪测{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": cost, "op_cost": 1,
            "atk": atk, "hp": hp, "keywords": [], "params": {}, "text": "",
            "effects": [], "order_effect": None, "cm_trigger": None}


def script_order(fid, steps, cost=1):
    return {"id": fid, "name": f"陪测指令{fid}", "country": "test",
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


def make_battle(subject=None, allies=None, foes=None, seed=11):
    pool = {"hq_dalei": dict(hq_card())}
    for f in fillers():
        pool[f["id"]] = f
    d0 = {"hq": "hq_dalei", "main": "dalei", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    d1 = {"hq": "hq_dalei", "main": "dalei", "cards": [f"t{i}" for i in range(24)],
          "allies": [], "minors": []}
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
    """把行动权交给指定玩家（用于让敌方单位攻击）"""
    b.current = pid
    b.players[pid].kredits = b.players[pid].kredit_max = 12


# ------------------------------------------------------------------ ① 数值
def t_specs():
    print("[数值核对：五张精英卡的费 / 行动费 / 类型 / 身材 / 词条]")
    elites = sorted([c for c in POOL.values()
                     if c["country"] == "dalei" and c["rarity"] == "elite"],
                    key=lambda c: c["weight"])
    check(len(elites) == 5, f"大累精英卡 5 张（{len(elites)}）")
    manual = [c for c in elites if c.get("manual")]
    check(len(manual) == 5, f"5 张全部为手工指定（{len(manual)}）")
    for name, want in WANT:
        c = next((x for x in elites if _same(x["name"], name)), None)
        if c is None:
            check(False, f"{name} 在大累精英槽位内", [x["name"] for x in elites])
            continue
        bad = [f"{k}: {c.get(k)} ≠ {v}" for k, v in want.items() if c.get(k) != v]
        desc = (f"{c['cost']}费 行动{c['op_cost']} {c.get('unit_type_name')}"
                f" {c['atk']}/{c['hp']}") if c["kind"] == R.KIND_UNIT else \
            f"{c['cost']}费 指令"
        check(not bad, f"{name}：{desc}", bad)
    check(BY_NAME["豹2A5"].get("params", {}).get(R.KW_ARMOR) == 2,
          "豹2A5 带重甲 2 参数")
    check("ktl-c2" not in BY_NAME, "ktl-c2 已被替换，卡池中不再存在")
    check(BY_NAME["F-35-D-2040"].get("if_undamaged", {}).get("atk") == 2,
          "F-35-D-2040 未受伤 +2 攻击力")
    check(BY_NAME["F-35-D-2040"].get("if_undamaged", {}).get("keywords") == [R.KW_FURY],
          "F-35-D-2040 未受伤获得奋战")


# ------------------------------------------------------------------ ② 豹2A5
def t_leopard_2a5():
    print("[豹2A5：部署抑制守护单位 + 攻击时 -1 重甲]")
    b = make_battle("豹2A5", foes=[(R.UNIT_INFANTRY, 3, 9)])
    # 场上放 3 个守护单位：敌方前线、敌方支援、友方支援，另放 1 个无守护对照
    guard_foe_front = put(b, 1, unit_card("gf", R.UNIT_INFANTRY, 2, 9,
                                         name="敌守护兵"), B.LINE_FRONT, 3)
    guard_foe_front.keywords.append(R.KW_GUARD)
    guard_foe_sup = put(b, 1, unit_card("gs", R.UNIT_INFANTRY, 2, 9,
                                       name="敌守护支援"), B.LINE_P1_SUPPORT, 3)
    guard_foe_sup.keywords.append(R.KW_GUARD)
    guard_ally = put(b, 0, unit_card("ga", R.UNIT_INFANTRY, 2, 9,
                                    name="友守护兵"), B.LINE_P0_SUPPORT, 3)
    guard_ally.keywords.append(R.KW_GUARD)
    plain_foe = put(b, 1, unit_card("pl", R.UNIT_INFANTRY, 2, 9,
                                   name="无守护兵"), B.LINE_FRONT, 4)
    u, info = deploy_subject(b, "豹2A5")
    check((u.atk, u.hp) == (9, 8), f"身材 9/8（{u.atk}/{u.hp}）")
    check(u.armor() == 2, f"重甲 2（{u.armor()}）")
    for x, label in ((guard_foe_front, "敌方前线守护"),
                     (guard_foe_sup, "敌方支援守护"),
                     (guard_ally, "友方守护")):
        check(x.inhibited and not x.has(R.KW_GUARD), f"{label}被抑制且失去守护")
        check(x.atk == 2 and x.max_hp == 9, f"{label}数值回卡面 2/9")
    check(not plain_foe.inhibited, "无守护单位不受影响")
    logs = " ".join(str(x.get("text", "")) for x in b.log)
    check("被抑制" in logs, "部署日志含抑制描述")

    # 攻击一次 → 重甲 2→1；再攻击 → 1→0（关键词一并移除）
    b2 = make_battle("豹2A5", foes=[(R.UNIT_INFANTRY, 2, 30)])
    u2, _ = deploy_subject(b2, "豹2A5")
    f2 = foe(b2)
    as_turn(b2, 0)
    u2.just_deployed = False
    u2.attacks_left = 1
    ok = b2.attack(0, u2.uid, f2.uid)
    check(ok[0] and u2.armor() == 1, f"第一次攻击后重甲 2→1（{u2.armor()}，{ok[1]}）")
    u2.attacks_left = 1
    ok = b2.attack(0, u2.uid, f2.uid)
    check(ok[0] and u2.armor() == 0, f"第二次攻击后重甲 1→0（{u2.armor()}）")
    check(R.KW_ARMOR not in u2.keywords, "重甲降到 0 时移除重甲关键词")

    # 减伤验证：重甲 2 时受 3 攻单位对战只掉 1 血
    b3 = make_battle("豹2A5")
    u3, _ = deploy_subject(b3, "豹2A5")
    put(b3, 1, unit_card("atk3", R.UNIT_INFANTRY, 3, 9, name="三攻兵"),
        B.LINE_FRONT, 2)
    b3._place(u3, B.LINE_FRONT, 0)
    u3.just_deployed = False
    as_turn(b3, 1)
    atk3 = [x for x in b3.units_of(1) if x.name == "三攻兵"][0]
    hp0 = u3.hp
    b3.attack(1, atk3.uid, u3.uid)
    check(u3.hp == hp0 - 1, f"重甲2 把 3 点对战伤害减到 1（{hp0} → {u3.hp}）")


# ------------------------------------------------------------------ ③ 雷霆破晓
def t_thunder_dawn():
    print("[雷霆破晓：全体 2 伤害 + 友方失去一个指挥点槽]")
    b = make_battle("雷霆破晓",
                    foes=[(R.UNIT_INFANTRY, 2, 2), (R.UNIT_INFANTRY, 2, 9),
                          (R.UNIT_INFANTRY, 2, 9)])
    foes = [x for x in b.units_of(1) if not x.is_hq]
    check(len(foes) == 3, f"敌方 3 个单位（{len(foes)}）")
    slot0 = b.players[0].kredit_max
    use_order(b, "雷霆破晓")
    dead = [x for x in foes if not x.alive]
    hurt = [x for x in foes if x.alive]
    check(len(dead) == 1, f"2 血的单位被打死（{len(dead)} 个）")
    check(all(x.hp == 7 for x in hurt),
          f"其余各受 2 点伤害（{[x.hp for x in hurt]}）")
    check(b.players[0].kredit_max == slot0 - 1,
          f"友方指挥点槽 -1（{slot0} → {b.players[0].kredit_max}）")
    check(b.players[1].kredit_max == 12, "敌方槽位未受影响")


# ------------------------------------------------------------------ ④ 闪电征服
def t_lightning_conquest():
    print("[闪电征服：友方全体获得免疫 + 闪击，直到回合结束]")
    b = make_battle("闪电征服", allies=[(R.UNIT_INFANTRY, 3, 9),
                                        (R.UNIT_INFANTRY, 3, 9)],
                    foes=[(R.UNIT_INFANTRY, 4, 9)])
    mine = [x for x in b.units_of(0) if not x.is_hq]
    check(len(mine) == 2, f"我方 2 个单位（{len(mine)}）")
    use_order(b, "闪电征服")
    check(all(x.has(R.KW_IMMUNE) for x in mine), "全部获得免疫")
    check(all(x.has(R.KW_BLITZ) for x in mine), "全部获得闪击")
    check(not foe(b).has(R.KW_IMMUNE), "敌方单位没有免疫")

    # 免疫 = 不吃伤害
    hp0 = [x.hp for x in mine]
    as_turn(b, 1)
    f = foe(b)
    f.just_deployed = False
    f.attacks_left = 2
    b.attack(1, f.uid, mine[0].uid)
    b.attack(1, f.uid, mine[1].uid)
    check([x.hp for x in mine] == hp0, f"挨打后不掉血（{hp0} → {[x.hp for x in mine]}）")

    # 免疫 = 敌方效果也指向不了
    b2 = make_battle("闪电征服", allies=[(R.UNIT_INFANTRY, 3, 9)],
                     foes=[(R.UNIT_INFANTRY, 4, 9)])
    m = [x for x in b2.units_of(0) if not x.is_hq][0]
    use_order(b2, "闪电征服")
    as_turn(b2, 1)
    ordc = script_order("ord_dmg", [{"op": "damage", "value": 5,
                                     "target": {"of": "enemies", "pick": "all"}}])
    b2.pool["ord_dmg"] = ordc
    b2.players[1].hand.append(B._copy_card(ordc))
    ok = b2.deploy(1, len(b2.players[1].hand) - 1)
    check(ok[0], f"敌方 AOE 指令打出（{ok[1]}）")
    check(m.hp == 9, f"免疫单位被效果跳过，未掉血（{m.hp}）")

    # 到下个回合失效
    b3 = make_battle("闪电征服", allies=[(R.UNIT_INFANTRY, 3, 9)],
                     foes=[(R.UNIT_INFANTRY, 4, 9)])
    m3 = [x for x in b3.units_of(0) if not x.is_hq][0]
    use_order(b3, "闪电征服")
    check(m3.has(R.KW_IMMUNE), "本回合有免疫")
    b3.end_turn()          # 我方回合结束
    check(not m3.has(R.KW_IMMUNE), "回合结束后免疫失效")
    check(not m3.has(R.KW_BLITZ), "回合结束后闪击失效")
    check(R.KW_IMMUNE not in m3.keywords and R.KW_BLITZ not in m3.keywords,
          "关键词确实从卡上移除（不是只改判定）")


# ------------------------------------------------------------------ ⑤ D287
def t_d287_draw_one_cost():
    print("[D287：部署抽 2 张花费为 1 的单位]")
    b = make_battle("D287")
    before = len(b.players[0].hand)   # 含那张 D287，部署后它会被移出
    deck0 = len(b.players[0].deck)
    u, _ = deploy_subject(b, "D287")
    n0 = before - 1                  # 不抽牌时的基线
    check((u.atk, u.hp) == (1, 3), f"身材 1/3（{u.atk}/{u.hp}）")
    got = b.players[0].hand[n0:]
    check(len(got) == 2, f"抽到 2 张（{len(got)}）")
    check(all(c.get("cost") == 1 for c in got),
          f"抽到的都是 1 费牌（{[c.get('cost') for c in got]}）")
    check(all(c.get("kind") == R.KIND_UNIT for c in got),
          "抽到的都是单位牌")
    check(len(b.players[0].deck) == deck0 - 2, "确实从卡组里拿走 2 张")

    # 只认 1 费：卡组前面塞几张 3 费的，应当跳过它们
    b2 = make_battle("D287")
    for i in range(4):
        b2.players[0].deck.insert(0, B._copy_card(unit_card(f"big{i}", R.UNIT_INFANTRY,
                                                            5, 5, cost=3)))
    before2 = len(b2.players[0].hand)
    deploy_subject(b2, "D287")
    got2 = b2.players[0].hand[before2 - 1:]
    check(len(got2) == 2 and all(c.get("cost") == 1 for c in got2),
          f"跳过 3 费牌，只抽 1 费单位（{[c.get('cost') for c in got2]}）")

    # 卡组里没有 1 费单位 → 抽不到（不疲劳、不报错）
    b3 = make_battle("D287")
    b3.players[0].deck = [B._copy_card(unit_card(f"big{i}", R.UNIT_INFANTRY,
                                                 5, 5, cost=5)) for i in range(6)]
    f0 = b3.players[0].fatigue
    before = len(b3.players[0].hand)   # 含那张 D287
    deploy_subject(b3, "D287")
    check(len(b3.players[0].hand) == before - 1,
          f"卡组无 1 费单位时不抽牌（{before} → {len(b3.players[0].hand)}）")
    check(b3.players[0].fatigue == f0, "不会因此触发疲劳")


# ------------------------------------------------------------------ ⑥ F-35-D-2040
def t_f35d_undamaged():
    print("[F-35-D-2040：未受伤时 +2 攻击力与奋战]")
    b = make_battle("F-35-D-2040", foes=[(R.UNIT_INFANTRY, 2, 9)])
    u, _ = deploy_subject(b, "F-35-D-2040")
    check((u.atk, u.hp) == (3, 4), f"基础身材 3/4（{u.atk}/{u.hp}）")
    check(u.has(R.KW_AMBUSH), "带伏击")
    check(u.undamaged, "满血 = 未受伤")
    check(u.eff_atk == 5, f"未受伤时攻击力 3+2=5（{u.eff_atk}）")
    check(u.has(R.KW_FURY), "未受伤时具有奋战")
    u.refresh_turn()
    check(u.attacks_left == 2, f"奋战 → 每回合 2 次攻击（{u.attacks_left}）")

    # 受伤后失去加成
    u.hp -= 1
    check(not u.undamaged, "掉血后 = 已受伤")
    check(u.eff_atk == 3, f"受伤后攻击力回到 3（{u.eff_atk}）")
    check(not u.has(R.KW_FURY), "受伤后没有奋战")
    u.refresh_turn()
    check(u.attacks_left == 1, f"受伤后每回合只能攻击 1 次（{u.attacks_left}）")
    check(u.has(R.KW_AMBUSH), "伏击是自带词条，不受受伤影响")

    # 完全修复后恢复
    u.hp = u.max_hp
    check(u.eff_atk == 5 and u.has(R.KW_FURY), "修复回满血后加成恢复")


# ------------------------------------------------------------------ ⑦ 卡面文案
def t_texts():
    print("[卡面文案]")
    pairs = [
        ("豹2A5", "攻击时：本单位获得 -1 重甲"),
        ("豹2A5", "部署：抑制所有具有守护的单位"),
        ("雷霆破晓", "对所有敌方单位造成 2 点伤害"),
        ("雷霆破晓", "友方失去一个指挥点槽"),
        ("闪电征服", "免疫"),
        ("闪电征服", "闪击"),
        ("闪电征服", "直到回合结束"),
        ("D287", "部署：抽 2 张花费为 1 的单位"),
        ("F-35-D-2040", "若本单位未受伤"),
        ("F-35-D-2040", "+2 攻击力"),
        ("F-35-D-2040", "奋战"),
    ]
    for name, kw in pairs:
        check(kw in BY_NAME[name]["text"], f"{name} 卡面含「{kw}」",
              BY_NAME[name]["text"][-70:])
    check("不是关键词" not in BY_NAME["豹2A5"]["text"], "卡面干净无调试残留")


def main():
    print("大累 5 张手工精英卡 —— 端到端验证")
    print("=" * 62)
    for fn in (t_specs, t_leopard_2a5, t_thunder_dawn,
               t_lightning_conquest, t_d287_draw_one_cost,
               t_f35d_undamaged, t_texts):
        fn()
    print("=" * 62)
    print(f"通过 {PASS} / {PASS + FAIL}")
    if FAIL:
        sys.exit(1)


if __name__ == "__main__":
    main()
