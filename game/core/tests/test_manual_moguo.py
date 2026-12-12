# -*- coding: utf-8 -*-
"""
末国 5 张手工精英卡 —— 端到端验证
==================================================
按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    末国·影73团    4k1 步兵 3/3     守护；部署：消灭一个攻击力不小于 5 的单位
    末国·EZI76-A   5k2 坦克 4/4     部署：使一个敌方单位变为 1/1，并使其获得 +3 行动花费
    末国·UM-海湾   3k2 战斗机 3/3   闪击；亡计：召集一张「UM-海湾」
    末国·MA20369   4k2 直升机 3/2   对步兵造成的伤害 +1；部署：压制所有敌方陆军，自身 +2/+1
    末国·扰乱      6k 指令          抑制所有敌方单位；友方攻击力总和随机分配至敌方目标
"""

import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import cardpool as CP        # noqa: E402
from game.core import rules as R            # noqa: E402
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
    ("影73团", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_INFANTRY, cost=4, op_cost=1,
                    atk=3, hp=3, keywords=[R.KW_GUARD])),
    ("EZI76-A", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_TANK, cost=5, op_cost=2,
                     atk=4, hp=4, keywords=[])),
    ("UM-海湾", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_FIGHTER, cost=3, op_cost=2,
                     atk=3, hp=3, keywords=[R.KW_BLITZ])),
    ("MA20369", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_HELICOPTER, cost=4, op_cost=2,
                     atk=3, hp=2, keywords=[])),
    ("扰乱", dict(kind=R.KIND_ORDER, cost=6)),
]


def hq_card():
    return POOL["hq_moguo"]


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


def unit_card(fid, ut, atk, hp, name=None, keywords=None):
    return {"id": fid, "name": name or f"陪测{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": 1, "op_cost": 1,
            "atk": atk, "hp": hp, "keywords": list(keywords or []), "params": {},
            "text": "", "effects": [], "order_effect": None, "cm_trigger": None}


def put(b, pid, card, line, slot, ready=True):
    u = B.Unit(B._copy_card(card), pid)
    b._place(u, line, slot)
    if ready:
        u.just_deployed = False
        u.moves_left, u.attacks_left = 1, 1
        u.has_acted_ever = True
    return u


def give_hand(b, pid, name_or_card):
    card = (B._copy_card(BY_NAME[name_or_card]) if isinstance(name_or_card, str)
            else B._copy_card(name_or_card))
    b.pool[card["id"]] = card
    b.players[pid].hand.append(card)
    return card


def play(b, pid, card):
    return b.deploy(pid, b.players[pid].hand.index(card))


def make_battle(kredits=12, seed=7):
    pool = {"hq_moguo": dict(hq_card())}
    for f in fillers():
        pool[f["id"]] = f
    d0 = {"hq": "hq_moguo", "main": "moguo", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    d1 = {"hq": "hq_moguo", "main": "moguo", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    b.players[0].kredits = b.players[0].kredit_max = kredits
    b.players[1].kredits = b.players[1].kredit_max = kredits
    return b


def _same(n, name):
    return n == name or n.endswith("·" + name)


# ---------------------------------------------------------------- 1. 数值
def test_stats():
    print("\n[1] 五张卡的数值 / 关键词 / 文案")
    for name, want in WANT:
        c = BY_NAME.get(name)
        check(c is not None, f"卡池里有「{name}」")
        if not c:
            continue
        ok = True
        for k, v in want.items():
            if k == "keywords":
                ok = ok and set(c.get("keywords") or []) == set(v)
            else:
                ok = ok and c.get(k) == v
        check(ok, f"{name} 数值命中 {want}", {k: c.get(k) for k in want})
        check(bool(c.get("manual")), f"{name} 是手工卡（非生成卡）")
        check(_same(c["name"], name), f"{name} 带「末国·」前缀", c["name"])

    elites = [c for c in POOL.values() if c["country"] == "moguo" and c["rarity"] == "elite"]
    manual = [c for c in elites if c.get("manual")]
    check(len(elites) == 5 and len(manual) == 5,
          "末国精英 5/5 全部为手工卡", (len(elites), len(manual)))

    check("攻击力不小于 5" in BY_NAME["影73团"]["text"], "影73团 卡面含攻击力条件")
    check("变为 1/1" in BY_NAME["EZI76-A"]["text"], "EZI76-A 卡面含「变为 1/1」")
    check("召集" in BY_NAME["UM-海湾"]["text"], "UM-海湾 卡面含「召集」")
    check("对步兵造成的伤害 +1" in BY_NAME["MA20369"]["text"], "MA20369 卡面含步兵增伤")
    check("随机分配" in BY_NAME["扰乱"]["text"], "扰乱 卡面含「随机分配」")


# ---------------------------------------------------------------- 2. 影73团
def test_ying73():
    print("\n[2] 影73团：部署消灭一个攻击力不小于 5 的单位")
    b = make_battle()
    big = put(b, 1, unit_card("big1", R.UNIT_TANK, 6, 6), B.LINE_FRONT, 0)
    small = put(b, 1, unit_card("sml1", R.UNIT_INFANTRY, 3, 3), B.LINE_FRONT, 1)
    card = give_hand(b, 0, "影73团")
    ok, msg = play(b, 0, card)
    check(ok, "影73团 部署成功", msg)
    check(not big.alive, "攻击力 6 的敌方单位被消灭")
    check(small.alive, "攻击力 3 的单位不受影响", small.atk)

    # 按当前面板攻击力判定：被 buff 到 5 的小单位也算
    b2 = make_battle(seed=8)
    buffed = put(b2, 1, unit_card("buf1", R.UNIT_INFANTRY, 4, 4), B.LINE_FRONT, 0)
    buffed.atk = 5
    c2 = give_hand(b2, 0, "影73团")
    play(b2, 0, c2)
    check(not buffed.alive, "被增益到攻击力 5 的单位同样会被消灭")

    # 没有符合条件的目标 → 效果落空，本体照常部署
    b3 = make_battle(seed=9)
    weak = put(b3, 1, unit_card("wk1", R.UNIT_INFANTRY, 2, 4), B.LINE_FRONT, 0)
    c3 = give_hand(b3, 0, "影73团")
    ok3, msg3 = play(b3, 0, c3)
    check(ok3, "无目标时部署本身照常完成", msg3)
    check(weak.alive, "无目标时没有任何单位被消灭")
    check(any(_same(u.name, "影73团") for u in b3.units_of(0)),
          "影73团 本体在场上")


# ---------------------------------------------------------------- 3. EZI76-A
def test_ezi76():
    print("\n[3] EZI76-A：使一个敌方单位变为 1/1，并使其获得 +3 行动花费")
    b = make_battle()
    beast = put(b, 1, unit_card("bs1", R.UNIT_TANK, 7, 8), B.LINE_FRONT, 0)
    beast.op_cost = 1
    other = put(b, 1, unit_card("bs2", R.UNIT_INFANTRY, 2, 3), B.LINE_FRONT, 1)
    card = give_hand(b, 0, "EZI76-A")
    ok, msg = play(b, 0, card)
    check(ok, "EZI76-A 部署成功", msg)
    check(beast.atk == 1 and beast.hp == 1 and beast.max_hp == 1,
          "目标变为 1/1（上限也改为 1）", (beast.atk, beast.hp, beast.max_hp))
    check(beast.op_cost == 4, "目标行动花费 1 → 4", beast.op_cost)
    check(other.atk == 2 and other.hp == 3, "其余敌方单位不受影响")

    # 已受伤的单位变为 1/1 后防御力按上限收缩
    b2 = make_battle(seed=11)
    hurt = put(b2, 1, unit_card("hu1", R.UNIT_TANK, 5, 9), B.LINE_FRONT, 0)
    hurt.hp = 7
    c2 = give_hand(b2, 0, "EZI76-A")
    play(b2, 0, c2)
    check(hurt.atk == 1 and hurt.hp == 1, "受伤目标同样变为 1/1",
          (hurt.atk, hurt.hp))


# ---------------------------------------------------------------- 4. UM-海湾
def test_umhaiwan():
    print("\n[4] UM-海湾：亡计召集一张「UM-海湾」")
    b = make_battle()
    card = give_hand(b, 0, "UM-海湾")
    ok, msg = play(b, 0, card)
    check(ok, "UM-海湾 部署成功", msg)
    first = next(u for u in b.units_of(0) if _same(u.name, "UM-海湾"))
    check(R.KW_BLITZ in first.keywords, "UM-海湾 带闪击")
    b._destroy(first)
    check(not first.alive, "本体被消灭")
    summoned = [u for u in b.units_of(0) if _same(u.name, "UM-海湾")]
    check(len(summoned) == 1, "亡计召集了一张 UM-海湾", len(summoned))
    if summoned:
        new = summoned[0]
        check(new.line == B.LINE_P0_SUPPORT, "召集的单位进入我方支援阵线",
              new.line)
        check(new.atk == 3 and new.hp == 3, "召集的单位数值 3/3", (new.atk, new.hp))
        check(new.can_act_now(), "召集的副本自带闪击，当回合即可行动（可立刻进攻）",
              (new.just_deployed, new.moves_left, new.attacks_left))
        # 召集出来的这张亡计照常生效（再死再召集）
        b._destroy(new)
        again = [u for u in b.units_of(0) if _same(u.name, "UM-海湾")]
        check(len(again) == 1, "召集出的单位被消灭后还会再召集一张", len(again))

    # 支援阵线满员时：死一个补一个（顶替自己腾出的格子）
    b2 = make_battle(seed=12)
    for s in range(4):
        put(b2, 0, unit_card(f"fill{s}", R.UNIT_INFANTRY, 1, 1),
            B.LINE_P0_SUPPORT, s)
    c2 = give_hand(b2, 0, "UM-海湾")
    ok2, msg2 = b2.deploy(0, b2.players[0].hand.index(c2))
    check(ok2, "支援线剩 1 格时部署成功", msg2)
    um2 = next(x for x in b2.units_of(0) if _same(x.name, "UM-海湾"))
    check(um2.slot == 4, "部署进最后一格", um2.slot)
    b2._destroy(um2)
    after2 = [x for x in b2.units_of(0) if _same(x.name, "UM-海湾")]
    check(len(after2) == 1 and after2[0].slot == 4,
          "满员时死一个补一个（新 UM 顶替原格）",
          [(x.slot) for x in after2])

    # 本体在前线阵亡、支援线满员 → 召集落空
    b3 = make_battle(seed=12)
    for s in range(5):
        put(b3, 0, unit_card(f"full{s}", R.UNIT_INFANTRY, 1, 1),
            B.LINE_P0_SUPPORT, s)
    um3 = put(b3, 0, BY_NAME["UM-海湾"], B.LINE_FRONT, 0)
    b3._destroy(um3)
    after3 = [x for x in b3.units_of(0) if _same(x.name, "UM-海湾")]
    check(len(after3) == 0, "前线阵亡且支援线满员时召集落空", len(after3))


# ---------------------------------------------------------------- 5. MA20369
def test_ma20369():
    print("\n[5] MA20369：对步兵伤害 +1；部署压制敌方陆军并自身 +2/+1")
    b = make_battle()
    inf = put(b, 1, unit_card("mi1", R.UNIT_INFANTRY, 1, 10), B.LINE_FRONT, 0)
    tank = put(b, 1, unit_card("mt1", R.UNIT_TANK, 1, 10), B.LINE_FRONT, 1)
    air = put(b, 1, unit_card("ma1", R.UNIT_FIGHTER, 1, 10), B.LINE_FRONT, 2)
    card = give_hand(b, 0, "MA20369")
    ok, msg = play(b, 0, card)
    check(ok, "MA20369 部署成功", msg)
    check(inf.suppressed and tank.suppressed, "敌方陆军（步兵/坦克）全部被压制")
    check(not air.suppressed, "敌方空军不被压制")
    ma = next(u for u in b.units_of(0) if _same(u.name, "MA20369"))
    check(ma.atk == 5 and ma.hp == 3, "部署后自身 +2/+1（3/2 → 5/3）",
          (ma.atk, ma.hp))

    # 主动攻击步兵：3 攻 + 1 = 4 点伤害（直升机打相邻阵线 → 敌方支援线）
    b2 = make_battle(seed=13)
    inf2 = put(b2, 1, unit_card("mi2", R.UNIT_INFANTRY, 1, 10),
               B.LINE_P1_SUPPORT, 0)
    ma2 = put(b2, 0, BY_NAME["MA20369"], B.LINE_FRONT, 0)
    ok2, msg2 = b2.attack(0, ma2.uid, inf2.uid)
    check(ok2, "攻击执行成功", msg2)
    check(inf2.hp == 6, "对步兵造成 3+1=4 点伤害", inf2.hp)
    check(ma2.hp == 2, "直升机攻击时不受反击伤害", ma2.hp)

    # 攻击坦克不吃加成
    b3 = make_battle(seed=14)
    tk = put(b3, 1, unit_card("mt2", R.UNIT_TANK, 0, 10),
             B.LINE_P1_SUPPORT, 0)
    ma3 = put(b3, 0, BY_NAME["MA20369"], B.LINE_FRONT, 0)
    b3.attack(0, ma3.uid, tk.uid)
    check(tk.hp == 7, "对坦克只造成 3 点伤害", tk.hp)

    # 被步兵攻击时，反击也吃 +1（敌方步兵从其支援线打前线）
    b4 = make_battle(seed=15)
    inf4 = put(b4, 1, unit_card("mi3", R.UNIT_INFANTRY, 1, 10),
               B.LINE_P1_SUPPORT, 0)
    ma4 = put(b4, 0, BY_NAME["MA20369"], B.LINE_FRONT, 0)
    b4.current = 1
    ok4, msg4 = b4.attack(1, inf4.uid, ma4.uid)
    check(ok4, "敌方步兵攻击执行成功", msg4)
    check(inf4.hp == 6, "反击步兵时也造成 3+1=4 点伤害", inf4.hp)


# ---------------------------------------------------------------- 6. 扰乱
def test_raoluan():
    print("\n[6] 扰乱：抑制全场 + 友方攻击力总和随机分配")
    b = make_battle()
    a1 = put(b, 0, unit_card("ra1", R.UNIT_TANK, 3, 5), B.LINE_FRONT, 0)
    a2 = put(b, 0, unit_card("ra2", R.UNIT_INFANTRY, 4, 5), B.LINE_FRONT, 1)
    e1 = put(b, 1, unit_card("re1", R.UNIT_INFANTRY, 2, 10),
             B.LINE_P1_SUPPORT, 0)
    e2 = put(b, 1, unit_card("re2", R.UNIT_TANK, 2, 10),
             B.LINE_P1_SUPPORT, 1)
    hq_before = b.players[1].hq.hp
    card = give_hand(b, 0, "扰乱")
    ok, msg = play(b, 0, card)
    check(ok, "扰乱 使用成功", msg)
    check(e1.inhibited and e2.inhibited, "所有敌方单位被抑制（效果与加成全部移除）")
    check(not e1.suppressed and not e2.suppressed,
          "抑制不等于压制：被抑制单位没有被压制（仍可行动）")
    dealt = ((10 - e1.hp) + (10 - e2.hp) + (hq_before - b.players[1].hq.hp))
    check(dealt == 7, "随机分配的总伤害 = 友方攻击力总和 3+4=7", dealt)
    check(a1.alive and a2.alive, "友方单位不受波及")

    # 没有友方单位 → 无伤害可分配
    b2 = make_battle(seed=16)
    f1 = put(b2, 1, unit_card("re3", R.UNIT_INFANTRY, 2, 10),
             B.LINE_P1_SUPPORT, 0)
    hb = b2.players[1].hq.hp
    c2 = give_hand(b2, 0, "扰乱")
    ok2, _ = play(b2, 0, c2)
    check(ok2, "无友方单位时指令照样能用")
    check(f1.hp == 10 and b2.players[1].hq.hp == hb, "攻击力总和为 0，无伤害分配")

    # 足够大的伤害会打死单位并继续分配
    b3 = make_battle(seed=17)
    for i, atk in enumerate((5, 6)):
        put(b3, 0, unit_card(f"ba{i}", R.UNIT_TANK, atk, 5), B.LINE_FRONT, i)
    weak = put(b3, 1, unit_card("we1", R.UNIT_INFANTRY, 0, 2),
               B.LINE_P1_SUPPORT, 0)
    hq3 = b3.players[1].hq.hp
    c3 = give_hand(b3, 0, "扰乱")
    play(b3, 0, c3)
    total_after = ((2 if not weak.alive else 2 - weak.hp)
                   + (hq3 - b3.players[1].hq.hp))
    check(total_after == 11, "总伤害 11 点全部落在敌方（死亡单位退出目标池）",
          total_after)
    check(b3.winner is None or b3.winner == 0, "总部被打爆时正常判胜")


# ---------------------------------------------------------------- 主流程
if __name__ == "__main__":
    test_stats()
    test_ying73()
    test_ezi76()
    test_umhaiwan()
    test_ma20369()
    test_raoluan()
    print(f"\n===== 末国精英卡测试：通过 {PASS} / 失败 {FAIL} =====")
    sys.exit(1 if FAIL else 0)
