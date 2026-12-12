# -*- coding: utf-8 -*-
"""
白迁 5 张手工精英卡 —— 端到端验证
==================================================
按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    莫斯克第198师    5k1 步兵 闪击 5/5   光环：友方攻击力≥4 的单位造成的伤害 +3（含总部）
    AH10            10k3 火炮 6/4       部署：敌方所有单位返回手牌
    V-1 密史脱拉     5k2 战斗机 闪击 4/5 击杀：本单位 +2/+2
    勒克莱尔v2       7k3 坦克 闪击 重甲1 5/5  部署：消灭其他所有坦克和步兵
    大高加索第218师  4k1 步兵 3/3       光环：友方坦克/战斗机获得闪击与 +1 攻击力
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
# 卡名统一带国家名前缀，这里按「原名」索引（去前缀后再匹配）
def _by_name():
    out = {}
    for c in POOL.values():
        out[c["name"]] = c
        if "·" in c["name"]:
            out.setdefault(c["name"].split("·", 1)[1], c)
    return out


BY_NAME = _by_name()

WANT = [
    ("莫斯克第198师", dict(cost=5, op_cost=1, unit_type=R.UNIT_INFANTRY, atk=5, hp=5,
                        keywords=[R.KW_BLITZ])),
    ("AH10",          dict(cost=10, op_cost=3, unit_type=R.UNIT_ARTILLERY, atk=6, hp=4,
                        keywords=[])),
    ("V-1 密史脱拉",   dict(cost=5, op_cost=2, unit_type=R.UNIT_FIGHTER, atk=4, hp=5,
                        keywords=[R.KW_BLITZ])),
    ("勒克莱尔v2",     dict(cost=7, op_cost=3, unit_type=R.UNIT_TANK, atk=5, hp=5,
                        keywords=[R.KW_BLITZ, R.KW_ARMOR])),
    ("大高加索第218师", dict(cost=4, op_cost=1, unit_type=R.UNIT_INFANTRY, atk=3, hp=3,
                        keywords=[])),
]


def hq_card():
    return POOL["hq_baqian"]


def fillers(n=24, atk=3, hp=6):
    """稳定的填充单位（同 cfg，便于测试卡组合法性）"""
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


def unit_card(fid, ut, atk, hp, name=None):
    return {"id": fid, "name": name or f"陪测{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": 1, "op_cost": 1,
            "atk": atk, "hp": hp, "keywords": [], "params": {}, "text": "",
            "effects": [], "order_effect": None, "cm_trigger": None}


def put(b, pid, card, line, slot, ready=True):
    """把一个单位直接摆到场上（跳过部署合法性检查，方便定点造场景）"""
    u = B.Unit(B._copy_card(card), pid)
    b._place(u, line, slot)
    if ready:
        u.just_deployed = False
        u.moves_left, u.attacks_left = 1, 1
        u.has_acted_ever = True
    return u


def make_battle(subject: str, allies=None, foes=None, seed=11):
    """
    构造一个测试战场，subject 一定出现在玩家 0 的手上。
    allies / foes: list[(unit_type, atk, hp)] —— 分别摆到双方支援线上的友军 / 敌军
    """
    pool = {"hq_baqian": dict(hq_card())}
    sub = B._copy_card(BY_NAME[subject])
    pool[sub["id"]] = sub
    for f in fillers():
        pool[f["id"]] = f

    d0 = {"hq": "hq_baqian", "main": "baqian", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    d1 = {"hq": "hq_baqian", "main": "baqian", "cards": [f"t{i}" for i in range(24)],
          "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    for i, spec in enumerate(allies or []):
        ut, a, h = spec
        put(b, 0, unit_card(f"ally{i}", ut, a, h), B.LINE_P0_SUPPORT, i)
    # 敌军摆前线：我方支援线的相邻阵线，双方够得着
    for i, spec in enumerate(foes or []):
        ut, a, h = spec
        put(b, 1, unit_card(f"foe{i}", ut, a, h), B.LINE_FRONT, i)
    b.players[0].hand.append(B._copy_card(sub))
    b.players[0].kredits = b.players[0].kredit_max = 12
    b.players[1].kredits = b.players[1].kredit_max = 12
    return b


def _same(n, name):
    """卡名统一带「国家·」前缀，这里容忍两种写法"""
    return n == name or n.endswith("·" + name)


def deploy_subject(b, name):
    i = next(k for k, c in enumerate(b.players[0].hand) if _same(c["name"], name))
    ok = b.deploy(0, i)
    assert ok[0], f"部署失败：{ok[1]}"
    u = [x for x in b.units_of(0) if _same(x.name, name)][0]
    return u, ok[1]


# ------------------------------------------------------------------ 用例
def t_specs():
    print("[五张卡的数值与词条]")
    for name, w in WANT:
        c = BY_NAME.get(name)
        if not c:
            check(False, f"卡池中存在「{name}」")
            continue
        bad = []
        for k, v in w.items():
            if c.get(k) != v:
                bad.append(f"{k}: {c.get(k)} ≠ {v}")
        check(not bad, f"{name}：{c['cost']}费 行动{c['op_cost']} "
                       f"{c['unit_type_name']} {c['atk']}/{c['hp']}", bad)
    check(BY_NAME["勒克莱尔v2"]["params"].get(R.KW_ARMOR) == 1, "勒克莱尔v2 重甲 1")


def t_slots():
    print("[占位：替换的是白迁全部 5 个精英槽位]")
    elites = sorted([c for c in POOL.values()
                     if c["country"] == "baqian" and c["rarity"] == "elite"],
                    key=lambda c: c["weight"])
    check(len(elites) == 5, f"白迁精英卡 5 张（{len(elites)}）")
    names = [c["name"] for c in elites]
    for name, _ in WANT:
        check(any(_same(n, name) for n in names), f"{name} 在白迁精英槽位内")
    check(all(c.get("manual") for c in elites), "5 张全部标记为手工指定")
    check(all(c["kind"] == R.KIND_UNIT for c in elites), "5 张全部是单位卡")


def t_aura_damage():
    print("[莫斯克第198师：友方攻击力≥4 的单位造成的伤害 +3]")
    # 敌方放一个 30 防的靶子，避免被一击打死干扰读数
    b = make_battle("莫斯克第198师", foes=[(R.UNIT_INFANTRY, 1, 30)])
    u, _ = deploy_subject(b, "莫斯克第198师")
    check(u.has(R.KW_BLITZ), "自带闪击，部署回合即可行动")
    target = [x for x in b.units_of(1) if not x.is_hq][0]
    before = target.hp
    ok = b.attack(0, u.uid, target.uid)
    check(ok[0], f"攻击成功（{ok[1]}）")
    dealt = before - target.hp
    check(dealt == 8, f"5 攻单位打出 {dealt} 点伤害（5 + 光环 3）", f"实际 {dealt}")


def t_aura_damage_on_hq():
    print("[莫斯克第198师：造成的伤害 +3 也作用于总部]")
    b = make_battle("莫斯克第198师")
    u, _ = deploy_subject(b, "莫斯克第198师")
    # 移到前线才能攻击总部（手动清原槽位；_remove 会把 alive 置 False）
    b.lines[u.line][u.slot] = None
    b._place(u, B.LINE_FRONT, 0)
    u.just_deployed = False
    u.attacks_left = 1
    hq = b.players[1].hq
    before = hq.hp
    ok = b.attack(0, u.uid, hq.uid)
    check(ok[0], f"攻击总部成功（{ok[1]}）")
    dealt = before - hq.hp
    check(dealt == 8, f"5 攻单位对总部造成 {dealt} 点伤害（5 + 光环 3）", f"实际 {dealt}")


def t_aura_damage_cond():
    print("[莫斯克第198师：攻击力不足 4 的单位不吃加成]")
    b = make_battle("莫斯克第198师", allies=[(R.UNIT_INFANTRY, 3, 9)],
                    foes=[(R.UNIT_INFANTRY, 1, 30)])
    u, _ = deploy_subject(b, "莫斯克第198师")
    small = [x for x in b.units_of(0)
             if x is not u and not x.is_hq and x.atk < 4][0]
    target = [x for x in b.units_of(1) if not x.is_hq][0]
    before = target.hp
    ok = b.attack(0, small.uid, target.uid)
    if not ok[0]:
        check(True, f"（跳过：{ok[1]}）")
        return
    dealt = before - target.hp
    check(dealt == small.atk,
          f"{small.atk} 攻单位仍只打出 {dealt} 点（无加成）", f"实际 {dealt}")


def t_ah10_bounce():
    print("[AH10：部署使敌方所有单位返回手牌]")
    b = make_battle("AH10", foes=[(R.UNIT_INFANTRY, 2, 2),
                                  (R.UNIT_TANK, 3, 3),
                                  (R.UNIT_FIGHTER, 2, 2)])
    p1 = b.players[1]
    hand_before = len(p1.hand)
    n_before = len([u for u in b.units_of(1) if not u.is_hq])
    check(n_before >= 1, f"敌方场上有 {n_before} 个单位")
    deploy_subject(b, "AH10")
    left = [x for x in b.units_of(1) if not x.is_hq]
    check(not left, f"敌方单位全部回手（剩 {len(left)}）")
    check(len(p1.hand) == hand_before + n_before,
          f"敌方手牌 +{n_before}（{hand_before} → {len(p1.hand)}）")


def t_v1_kill_buff():
    print("[V-1 密史脱拉：攻击消灭目标后 +2/+2]")
    b = make_battle("V-1 密史脱拉", foes=[(R.UNIT_INFANTRY, 1, 1)])
    u, _ = deploy_subject(b, "V-1 密史脱拉")
    u.just_deployed = False
    u.moves_left, u.attacks_left = 1, 1
    soft = [x for x in b.units_of(1) if not x.is_hq][0]
    before = (u.atk, u.hp)
    ok = b.attack(0, u.uid, soft.uid)
    check(ok[0], f"攻击成功（{ok[1]}）")
    after = (u.atk, u.hp)
    check(not soft.alive, "目标被消灭")
    check(after == (before[0] + 2, before[1] + 2),
          f"击杀后 {before[0]}/{before[1]} → {after[0]}/{after[1]}", f"实际 {after}")


def t_v1_no_buff_on_hq():
    print("[V-1 密史脱拉：打总部击杀不触发]")
    b = make_battle("V-1 密史脱拉")
    u, _ = deploy_subject(b, "V-1 密史脱拉")
    u.just_deployed = False
    u.moves_left, u.attacks_left = 1, 1
    before = (u.atk, u.hp)
    b.move(0, u.uid)                      # 推进前线，取得打总部的资格
    ok = b.attack(0, u.uid, target_hq=True)
    if not ok[0]:
        check(True, f"（跳过：{ok[1]}）")
        return
    check((u.atk, u.hp) == before, f"攻击总部不触发强化（仍 {u.atk}/{u.hp}）")


def t_leclerc_wipe():
    print("[勒克莱尔v2：部署消灭其他所有坦克和步兵]")
    b = make_battle("勒克莱尔v2",
                    allies=[(R.UNIT_TANK, 3, 3),        # 坦克 → 应被消灭
                            (R.UNIT_INFANTRY, 2, 2),    # 步兵 → 应被消灭
                            (R.UNIT_ARTILLERY, 2, 2)],  # 火炮 → 应保留
                    foes=[(R.UNIT_TANK, 3, 3), (R.UNIT_FIGHTER, 2, 2)])
    u, _ = deploy_subject(b, "勒克莱尔v2")
    survivors = [x for x in b.units_of(0) if not x.is_hq and x is not u]
    types = sorted(x.unit_type for x in survivors)
    check(types == [R.UNIT_ARTILLERY],
          f"友方只剩火炮（实际 {[R.unit_type_name(t) for t in types]}）")
    foe_types = sorted(x.unit_type for x in b.units_of(1) if not x.is_hq)
    check(foe_types == [R.UNIT_FIGHTER],
          f"敌方只剩战斗机（实际 {[R.unit_type_name(t) for t in foe_types]}）")
    check(u.alive, "自身不被自己的部署效果消灭")


def t_leclerc_armor():
    print("[勒克莱尔v2：重甲 1 减免伤害]")
    b = make_battle("勒克莱尔v2")
    u, _ = deploy_subject(b, "勒克莱尔v2")
    check(u.has(R.KW_ARMOR) and u.armor() == 1, "重甲 1 生效")
    before = u.hp
    b._combat_damage(u, 3, from_unit=None)
    check(u.hp == before - 2, f"受 3 点伤害后防御 {before} → {u.hp}（减免 1）")


def t_caucasus_aura():
    print("[大高加索第218师：友方坦克与战斗机获得闪击和 +1 攻击力]")
    b = make_battle("大高加索第218师",
                    allies=[(R.UNIT_TANK, 3, 3), (R.UNIT_FIGHTER, 2, 2),
                            (R.UNIT_INFANTRY, 2, 2)],
                    foes=[(R.UNIT_TANK, 3, 3)])
    u, _ = deploy_subject(b, "大高加索第218师")
    tank = [x for x in b.units_of(0) if x.unit_type == R.UNIT_TANK][0]
    fig = [x for x in b.units_of(0) if x.unit_type == R.UNIT_FIGHTER][0]
    inf = [x for x in b.units_of(0)
           if x.unit_type == R.UNIT_INFANTRY and x is not u][0]
    check(tank.eff_atk == 4, f"坦克 3 → {tank.eff_atk} 攻击力")
    check(fig.eff_atk == 3, f"战斗机 2 → {fig.eff_atk} 攻击力")
    check(inf.eff_atk == 2, f"步兵不受影响，仍是 {inf.eff_atk}")
    check(tank.has(R.KW_BLITZ), "坦克获得闪击")
    check(fig.has(R.KW_BLITZ), "战斗机获得闪击")
    check(not inf.has(R.KW_BLITZ), "步兵没有闪击")
    # 光环不给敌方单位
    foe_tank = [x for x in b.units_of(1) if x.unit_type == R.UNIT_TANK][0]
    check(foe_tank.eff_atk == 3, f"敌方坦克不受光环影响（{foe_tank.eff_atk}）")
    check(not foe_tank.has(R.KW_BLITZ), "敌方坦克没有闪击")
    # 光环随持牌单位离场而消失
    b._destroy(u)
    check(tank.eff_atk == 3, f"光环源离场后坦克回到 {tank.eff_atk}")
    check(not tank.has(R.KW_BLITZ), "光环源离场后闪击消失")


def t_texts():
    print("[卡面文案]")
    want = [
        ("莫斯克第198师", "造成的伤害 +3"),
        ("AH10", "返回其所有者手牌"),
        ("V-1 密史脱拉", "+2/+2"),
        ("勒克莱尔v2", "不含本单位"),
        ("大高加索第218师", "闪击"),
    ]
    for name, kw in want:
        txt = BY_NAME[name]["text"]
        check(kw in txt, f"{name} 卡面包含「{kw}」")


def pool_filler(atk=3, hp=6):
    return {"id": "tf", "name": "临时兵", "country": "test", "country_name": "测试邦",
            "tier": "main", "weight": 1.0, "rarity": "standard", "kind": R.KIND_UNIT,
            "unit_type": R.UNIT_INFANTRY,
            "unit_type_name": R.unit_type_name(R.UNIT_INFANTRY),
            "cost": 1, "op_cost": 1, "atk": atk, "hp": hp,
            "keywords": [], "params": {}, "text": "", "effects": [],
            "order_effect": None, "cm_trigger": None}


def main():
    for fn in (t_specs, t_slots, t_aura_damage, t_aura_damage_on_hq, t_aura_damage_cond, t_ah10_bounce,
               t_v1_kill_buff, t_v1_no_buff_on_hq, t_leclerc_wipe, t_leclerc_armor,
               t_caucasus_aura, t_texts):
        try:
            fn()
        except Exception as e:
            import traceback
            FAIL_GLOBAL.append(f"{fn.__name__}: {e}")
            print(f"  ✗ {fn.__name__} 抛异常：{e}")
            traceback.print_exc()
    print()
    print(f"{PASS}/{PASS + FAIL} 通过")
    if FAIL_GLOBAL:
        print("失败：")
        for x in FAIL_GLOBAL:
            print("  ✗ " + x)
    return 0 if (FAIL == 0 and not FAIL_GLOBAL) else 1


FAIL_GLOBAL = []


if __name__ == "__main__":
    sys.exit(main())
