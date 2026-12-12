# -*- coding: utf-8 -*-
"""
无黑 5 张手工精英卡 —— 端到端验证
==================================================
按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    无黑·海啸师        7k2 步兵 闪击 5/6       攻击时：使友方卡组顶单位 +2/+1
    无黑·M2A1艾布拉姆斯 8k2 坦克 闪击 重甲1 6/6 友方回合开始：获得冲击
    无黑·战略轰炸      6k 指令                 敌方支援阵线全体 3 伤害 + 削 1 槽
    无黑·第3海军陆战队 4k1 步兵 2/3            友方额外获槽：随机友军 +2/+2
    无黑·M2A2-1枪骑兵  10k3 坦克 闪击 重甲2 8/8 在前线时友方总部防御不低于 1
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
    ("海啸师",        dict(cost=7, op_cost=2, unit_type=R.UNIT_INFANTRY, atk=5, hp=6,
                        keywords=[R.KW_BLITZ])),
    ("M2A1艾布拉姆斯", dict(cost=8, op_cost=2, unit_type=R.UNIT_TANK, atk=6, hp=6,
                        keywords=[R.KW_BLITZ, R.KW_ARMOR])),
    ("战略轰炸",      dict(cost=6, kind=R.KIND_ORDER)),
    ("第3海军陆战队",  dict(cost=4, op_cost=1, unit_type=R.UNIT_INFANTRY, atk=2, hp=3,
                        keywords=[])),
    ("M2A2-1枪骑兵",  dict(cost=10, op_cost=3, unit_type=R.UNIT_TANK, atk=8, hp=8,
                        keywords=[R.KW_BLITZ, R.KW_ARMOR])),
]


def hq_card():
    return POOL["hq_wuhei"]


def fillers(n=24, atk=3, hp=6):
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
    u = B.Unit(B._copy_card(card), pid)
    b._place(u, line, slot)
    if ready:
        u.just_deployed = False
        u.moves_left, u.attacks_left = 1, 1
        u.has_acted_ever = True
    return u


def make_battle(subject=None, allies=None, foes=None, seed=11):
    pool = {"hq_wuhei": dict(hq_card())}
    for f in fillers():
        pool[f["id"]] = f
    d0 = {"hq": "hq_wuhei", "main": "wuhei", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    d1 = {"hq": "hq_wuhei", "main": "wuhei", "cards": [f"t{i}" for i in range(24)],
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


# ------------------------------------------------------------------ 用例
def t_specs():
    print("[数值核对：五张卡的费 / 行动费 / 类型 / 身材 / 词条]")
    elites = sorted([c for c in POOL.values()
                     if c["country"] == "wuhei" and c["rarity"] == "elite"],
                    key=lambda c: c["weight"])
    check(len(elites) == 5, f"无黑精英卡 5 张（{len(elites)}）")
    names = [c["name"] for c in elites]
    for name, want in WANT:
        c = next((x for x in elites if _same(x["name"], name)), None)
        if c is None:
            check(False, f"{name} 在无黑精英槽位内", names)
            continue
        bad = [f"{k}: {c.get(k)} ≠ {v}" for k, v in want.items() if c.get(k) != v]
        desc = (f"{c['cost']}费 行动{c['op_cost']} {c.get('unit_type_name') or c['kind']}"
                f" {c['atk']}/{c['hp']}") if c["kind"] == R.KIND_UNIT else f"{c['cost']}费 指令"
        check(not bad, f"{name}：{desc}", bad)
    check(BY_NAME["M2A1艾布拉姆斯"]["params"].get(R.KW_ARMOR) == 1, "M2A1 重甲 1")
    check(BY_NAME["M2A2-1枪骑兵"]["params"].get(R.KW_ARMOR) == 2, "枪骑兵 重甲 2")


def t_haixiao_deck_buff():
    print("[海啸师：攻击时使友方卡组顶单位 +2/+1]")
    b = make_battle("海啸师", foes=[(R.UNIT_INFANTRY, 2, 9)])
    u, _ = deploy_subject(b, "海啸师")
    # 保证卡组顶是已知的单位牌
    top = B._copy_card(b.pool["t5"])
    b.players[0].deck.insert(0, top)
    a0, h0 = top["atk"], top["hp"]
    u.just_deployed = False
    u.attacks_left = 1
    foe = [x for x in b.units_of(1) if not x.is_hq][0]
    ok = b.attack(0, u.uid, foe.uid)
    check(ok[0], f"攻击成功（{ok[1]}）")
    check(top["atk"] == a0 + 2 and top["hp"] == h0 + 1,
          f"卡组顶单位 {a0}/{h0} → {top['atk']}/{top['hp']}（+2/+1）",
          f"{top['atk']}/{top['hp']}")


def t_abrams_shock():
    print("[M2A1艾布拉姆斯：友方回合开始时获得冲击]")
    b = make_battle("M2A1艾布拉姆斯")
    u, _ = deploy_subject(b, "M2A1艾布拉姆斯")
    check(not u.has(R.KW_SHOCK), "部署当回合尚无冲击")
    b.end_turn()          # 交给对手
    b.end_turn()          # 回到我方 → 触发 turn_start
    alive = [x for x in b.units_of(0) if _same(x.name, "M2A1艾布拉姆斯")]
    check(bool(alive), "单位仍在场")
    check(alive and alive[0].has(R.KW_SHOCK), "我方回合开始后获得「冲击」")


def t_strategic_bombing():
    print("[战略轰炸：敌方支援阵线全体 3 伤害 + 削 1 槽]")
    # 敌方支援线放两个单位，前线放一个（不该被打到）
    b = make_battle("战略轰炸")
    put(b, 1, unit_card("fs0", R.UNIT_INFANTRY, 2, 9), B.LINE_P1_SUPPORT, 0)
    put(b, 1, unit_card("fs1", R.UNIT_TANK, 2, 9), B.LINE_P1_SUPPORT, 1)
    front = put(b, 1, unit_card("ff0", R.UNIT_INFANTRY, 2, 9), B.LINE_FRONT, 3)
    slot_before = b.players[1].kredit_max
    i = next(k for k, c in enumerate(b.players[0].hand) if _same(c["name"], "战略轰炸"))
    b.players[0].kredits = 12
    ok = b.deploy(0, i)
    sup = [x for x in b.units_of(1) if x.line == B.LINE_P1_SUPPORT and not x.is_hq]
    hurt = [x for x in sup if x.max_hp - x.hp == 3 or not x.alive]
    check(ok[0], f"指令可打出（{ok[1]}）")
    check(len(hurt) >= 2, f"敌方支援阵线单位各受 3 点伤害（{len(hurt)} 个）")
    check(front.hp == front.max_hp, "前线单位不受影响（只打支援阵线）")
    check(b.players[1].kredit_max == slot_before - 1,
          f"敌方指挥点槽 {slot_before} → {b.players[1].kredit_max}")


def t_marines_slot_gain():
    print("[第3海军陆战队：友方额外获得指挥点槽时，随机友军 +2/+2]")
    b = make_battle("第3海军陆战队")
    u, _ = deploy_subject(b, "第3海军陆战队")
    mate = put(b, 0, unit_card("mate", R.UNIT_INFANTRY, 3, 3), B.LINE_P0_SUPPORT, 4)
    a0, h0 = mate.atk, mate.hp
    b.players[0].kredit_max = 6          # 留出扩张空间
    before = b.players[0].kredit_max
    b.player_gain_slot(0, 1)
    check(b.players[0].kredit_max == before + 1,
          f"槽位 {before} → {b.players[0].kredit_max}")
    buffed = [x for x in b.units_of(0) if not x.is_hq and x.atk > a0]
    check(bool(buffed), f"有友方单位获得 +2/+2（{[(x.name, x.atk, x.hp) for x in buffed]}）")
    # 回合自然增长不该触发
    b2 = make_battle("第3海军陆战队")
    u2, _ = deploy_subject(b2, "第3海军陆战队")
    m2 = put(b2, 0, unit_card("mate2", R.UNIT_INFANTRY, 3, 3), B.LINE_P0_SUPPORT, 4)
    b2.end_turn(); b2.end_turn()
    check(m2.atk == 3 and m2.hp == 3,
          "每回合自然 +1 槽不触发（仅「额外获得」才触发）",
          f"{m2.atk}/{m2.hp}")


def t_lancer_hq_floor():
    print("[M2A2-1枪骑兵：本单位在前线时，友方总部防御无法降至 1 以下]")
    b = make_battle("M2A2-1枪骑兵")
    u, _ = deploy_subject(b, "M2A2-1枪骑兵")
    check(b.hq_floor(0) == 0, "在支援线时总部无保护（需在前线）", b.hq_floor(0))
    # 推到前线
    u.just_deployed = False
    u.moves_left = 1
    ok = b.move(0, u.uid, B.LINE_FRONT) if hasattr(b, "move") else (False, "")
    if not ok[0]:
        b._remove(u)
        u.line = -1
        b._place(u, B.LINE_FRONT, 0)
        u.alive = True
    check(b.hq_floor(0) == 1, "进入前线后总部防御下限 = 1")
    hq = b.players[0].hq
    hq.hp = 2
    b._check_win()
    check(hq.hp == 2, f"总部 2 防不受影响（{hq.hp}）")
    hq.hp = 0
    b._check_win()
    check(hq.hp == 1, f"总部被打下时钳到 1（{hq.hp}）")
    check(b.winner is None, "总部未被摧毁，对局继续")
    # 单位离场后保护消失
    b._remove(u)
    check(b.hq_floor(0) == 0, "单位离场后总部下限回到 0")
    hq.hp = 0
    b._check_win()
    check(b.winner == 1, f"单位离场后总部可被摧毁（winner={b.winner}）")


def t_texts():
    print("[卡面文案：完整可读，不再用「跳费 / 炸槽」黑话]")
    want = [
        ("海啸师", "卡组顶"),
        ("M2A1艾布拉姆斯", "冲击"),
        ("战略轰炸", "造成 3 点伤害"),
        ("第3海军陆战队", "指挥点槽"),
        ("M2A2-1枪骑兵", "总部防御力无法降至 1 以下"),
    ]
    for name, kw in want:
        txt = BY_NAME[name]["text"]
        check(kw in txt, f"{name} 卡面包含「{kw}」")
    check(all("★" not in BY_NAME[n]["text"] for n, _ in want),
          "卡面无 ★ 黑话标记（效果已展开写全）")


def main():
    for fn in (t_specs, t_haixiao_deck_buff, t_abrams_shock, t_strategic_bombing,
               t_marines_slot_gain, t_lancer_hq_floor, t_texts):
        try:
            fn()
        except Exception as ex:
            import traceback
            FAIL_NOW = True
            print(f"  ✗ {fn.__name__} 抛异常：{ex}")
            traceback.print_exc()
    print()
    print(f"{PASS}/{PASS + FAIL} 通过")
    if FAIL:
        print("失败：")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
