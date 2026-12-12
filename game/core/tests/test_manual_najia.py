# -*- coding: utf-8 -*-
"""
拿加 5 张手工精英卡 —— 端到端验证
==================================================
按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    拿加·Su-58          3k2 战斗机 2/3     友方单位部署或加入时，使其获得 +1/+1 和闪击
    拿加·晨港4师        5k1 步兵 4/4       部署：消灭一个受伤单位
    拿加·战略重心       7k 指令             抉择：消灭所有陆军 / 消灭所有空军
    拿加·近卫步兵第1旅  9k2 步兵 9/9       闪击 守护；若在手中，敌方抽牌时获得 -1 花费
    拿加·Su-30          4k2 战斗机 4/4     闪击；部署：随机消灭一个友方单位；亡计：抽一张牌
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
    ("Su-58", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_FIGHTER, cost=3, op_cost=2,
                   atk=2, hp=3, keywords=[])),
    ("晨港4师", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_INFANTRY, cost=5, op_cost=1,
                    atk=4, hp=4, keywords=[])),
    ("战略重心", dict(kind=R.KIND_ORDER, cost=7)),
    ("近卫步兵第1旅", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_INFANTRY, cost=9, op_cost=2,
                         atk=9, hp=9, keywords=[R.KW_BLITZ, R.KW_GUARD])),
    ("Su-30", dict(kind=R.KIND_UNIT, unit_type=R.UNIT_FIGHTER, cost=4, op_cost=2,
                   atk=4, hp=4, keywords=[R.KW_BLITZ])),
]


def hq_card():
    return POOL["hq_najia"]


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
    """把一张卡放进手牌（返回这张牌实例）"""
    card = (B._copy_card(BY_NAME[name_or_card]) if isinstance(name_or_card, str)
            else B._copy_card(name_or_card))
    b.pool[card["id"]] = card
    b.players[pid].hand.append(card)
    return card


def play(b, pid, card):
    return b.deploy(pid, b.players[pid].hand.index(card))


def make_battle(kredits=12, seed=7):
    pool = {"hq_najia": dict(hq_card())}
    for f in fillers():
        pool[f["id"]] = f
    d0 = {"hq": "hq_najia", "main": "najia", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    d1 = {"hq": "hq_najia", "main": "najia", "cards": [f"t{i}" for i in range(20)],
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
        check(_same(c["name"], name), f"{name} 带「拿加·」前缀", c["name"])

    elites = [c for c in POOL.values() if c["country"] == "najia" and c["rarity"] == "elite"]
    manual = [c for c in elites if c.get("manual")]
    check(len(elites) == 5 and len(manual) == 5,
          "拿加精英 5/5 全部为手工卡（5 个权重各 1 张）", (len(elites), len(manual)))

    check("部署：消灭一个受伤单位" in BY_NAME["晨港4师"]["text"],
          "晨港4师 卡面含「部署：消灭一个受伤单位」")
    check("抉择" in BY_NAME["战略重心"]["text"],
          "战略重心 卡面含「抉择」", BY_NAME["战略重心"]["text"])
    check("敌方每次抽牌时" in BY_NAME["近卫步兵第1旅"]["text"],
          "近卫步兵第1旅 卡面含「敌方每次抽牌时」", BY_NAME["近卫步兵第1旅"]["text"])
    check("亡计" in BY_NAME["Su-30"]["text"], "Su-30 卡面含「亡计」")


# ---------------------------------------------------------------- 2. Su-58：部署 / 加入
def test_su58():
    print("\n[2] Su-58：友方单位部署或加入时，使其 +1/+1 并获得闪击")
    b = make_battle()
    su = put(b, 0, BY_NAME["Su-58"], B.LINE_P0_SUPPORT, 0)

    # 部署
    ally = unit_card("a1", R.UNIT_INFANTRY, 2, 2)
    b.pool["a1"] = ally
    b.players[0].hand.append(ally)
    b.deploy(0, len(b.players[0].hand) - 1)
    new = next(u for u in b.units_of(0) if u.card["id"] == "a1")
    check(new.atk == 3 and new.hp == 3, "部署的友军获得 +1/+1", (new.atk, new.hp))
    check(R.KW_BLITZ in new.keywords, "部署的友军获得闪击", new.keywords)
    check(su.atk == 2 and su.hp == 3, "Su-58 自己部署时不会给自己加成", (su.atk, su.hp))

    # 召唤（加入阵线）
    tank = unit_card("s1", R.UNIT_TANK, 2, 2)
    b.pool["s1"] = tank
    u2 = b.summon(0, tank, B.LINE_FRONT)
    check(u2 is not None, "召唤成功")
    if u2:
        check(u2.atk == 3 and u2.hp == 3, "加入阵线的友军也获得 +1/+1", (u2.atk, u2.hp))
        check(R.KW_BLITZ in u2.keywords, "加入阵线的友军也获得闪击", u2.keywords)

    # 敌方单位部署不触发
    foe = unit_card("e1", R.UNIT_INFANTRY, 2, 2)
    b.pool["e1"] = foe
    b.players[1].hand.append(foe)
    b.current = 1
    b.deploy(1, len(b.players[1].hand) - 1)
    b.current = 0
    ef = next(u for u in b.units_of(1) if u.card["id"] == "e1")
    check(ef.atk == 2 and ef.hp == 2, "敌方单位部署不享受 Su-58", (ef.atk, ef.hp))


# ---------------------------------------------------------------- 3. 晨港4师
def test_chengang():
    print("\n[3] 晨港4师：部署消灭一个受伤单位")
    b = make_battle()
    hurt = put(b, 1, unit_card("h1", R.UNIT_INFANTRY, 2, 5), B.LINE_FRONT, 0)
    hurt.hp = 2
    fresh = put(b, 1, unit_card("h2", R.UNIT_INFANTRY, 2, 5), B.LINE_FRONT, 1)
    card = give_hand(b, 0, "晨港4师")
    play(b, 0, card)
    check(not hurt.alive, "受伤单位被消灭", hurt.hp)
    check(fresh.alive, "未受伤单位不受影响", fresh.hp)

    # 场上没有受伤单位 → 效果落空
    b2 = make_battle(seed=8)
    ok_unit = put(b2, 1, unit_card("h3", R.UNIT_INFANTRY, 2, 5), B.LINE_FRONT, 0)
    c2 = give_hand(b2, 0, "晨港4师")
    play(b2, 0, c2)
    check(ok_unit.alive, "没有受伤单位时不消灭任何单位", ok_unit.hp)


# ---------------------------------------------------------------- 4. 战略重心：抉择
def test_zhiliang():
    print("\n[4] 战略重心：抉择消灭所有陆军 / 空军（全场无差别，含友方）")

    def setup(seed):
        b = make_battle(seed=seed)
        land1 = put(b, 1, unit_card("l1", R.UNIT_INFANTRY, 2, 4), B.LINE_FRONT, 0)
        land2 = put(b, 1, unit_card("l2", R.UNIT_TANK, 3, 4), B.LINE_FRONT, 1)
        land3 = put(b, 1, unit_card("l3", R.UNIT_ARTILLERY, 2, 4), B.LINE_FRONT, 2)
        air = put(b, 1, unit_card("a1", R.UNIT_FIGHTER, 3, 3), B.LINE_P1_SUPPORT, 0)
        mine = put(b, 0, unit_card("m1", R.UNIT_INFANTRY, 4, 4), B.LINE_P0_SUPPORT, 0)
        return b, (land1, land2, land3, air, mine)

    card = BY_NAME["战略重心"]
    check(bool(card.get("choices")) and len(card["choices"]) == 2,
          "卡面写入两个抉择模式", card.get("choices"))

    b, (land1, land2, land3, air, mine) = setup(11)
    c = give_hand(b, 0, "战略重心")
    b.deploy(0, b.players[0].hand.index(c), -1, choice=0)
    check(not land1.alive and not land2.alive and not land3.alive,
          "选「陆军」：敌方步兵 / 坦克 / 火炮全部被消灭",
          (land1.alive, land2.alive, land3.alive))
    check(air.alive, "选「陆军」：敌方战斗机存活")
    check(not mine.alive, "选「陆军」：我方陆军同样被消灭（全场无差别）")

    b, (land1, land2, land3, air, mine) = setup(12)
    c = give_hand(b, 0, "战略重心")
    b.deploy(0, b.players[0].hand.index(c), -1, choice=1)
    check(not air.alive, "选「空军」：敌方战斗机被消灭")
    check(land1.alive and land2.alive and land3.alive, "选「空军」：敌方陆军存活")
    check(mine.alive, "选「空军」：我方陆军（非空军）不受影响")

    # 未传 choice 时默认第一个模式（AI / 兜底）
    b, (land1, land2, land3, air, mine) = setup(13)
    c = give_hand(b, 0, "战略重心")
    b.deploy(0, b.players[0].hand.index(c))
    check(not land1.alive and air.alive, "未指定抉择时取第一个模式（陆军）",
          (land1.alive, air.alive))


# ---------------------------------------------------------------- 5. 近卫步兵第1旅
def test_guard_brigade():
    print("\n[5] 近卫步兵第1旅：在手中时，敌方抽牌获得 -1 花费")
    b = make_battle()
    b.players[1].hand.clear()                 # 避免手牌上限干扰
    card = give_hand(b, 0, "近卫步兵第1旅")
    check(card["cost"] == 9, "初始花费 9", card["cost"])

    b.draw_cards(1, 1)
    check(card["cost"] == 8, "敌方抽 1 张 → 花费 8", card["cost"])
    b.draw_cards(1, 2)
    check(card["cost"] == 6, "敌方再抽 2 张 → 花费 6", card["cost"])

    b.draw_cards(0, 1)
    check(card["cost"] == 6, "我方自己抽牌不减费", card["cost"])

    b.players[1].hand.clear()
    for _ in range(10):
        b.draw_cards(1, 1)
        b.players[1].hand.clear()
    check(card["cost"] == 0, "花费最低降到 0，不会变负", card["cost"])

    # 不在手里（已上场）时不再减费
    b2 = make_battle(seed=9)
    b2.players[1].hand.clear()
    u = put(b2, 0, BY_NAME["近卫步兵第1旅"], B.LINE_P0_SUPPORT, 0)
    b2.draw_cards(1, 1)
    check(u.atk == 9 and u.hp == 9, "已上场的单位不会被减费影响", (u.atk, u.hp))


# ---------------------------------------------------------------- 6. Su-30
def test_su30():
    print("\n[6] Su-30：部署随机消灭一个友方单位；亡计抽一张牌")
    b = make_battle()
    ally = put(b, 0, unit_card("a1", R.UNIT_INFANTRY, 2, 3), B.LINE_P0_SUPPORT, 0)
    card = give_hand(b, 0, "Su-30")
    play(b, 0, card)
    su = next((u for u in b.units_of(0) if u.card["id"] == card["id"]), None)
    check(su is not None, "Su-30 成功部署")
    check(not ally.alive, "唯一其他友军被随机消灭", ally.hp)
    check(su is not None and su.alive, "Su-30 不会消灭自己")

    # 没有其他友军时：效果落空，自己活着
    b2 = make_battle(seed=10)
    c2 = give_hand(b2, 0, "Su-30")
    play(b2, 0, c2)
    su2 = next((u for u in b2.units_of(0) if u.card["id"] == c2["id"]), None)
    check(su2 is not None and su2.alive, "场上没有其他友军时 Su-30 正常存活")

    # 亡计：抽一张牌
    b3 = make_battle(seed=14)
    su3 = put(b3, 0, BY_NAME["Su-30"], B.LINE_P0_SUPPORT, 0)
    h0 = len(b3.players[0].hand)
    b3._destroy(su3)
    check(len(b3.players[0].hand) == h0 + 1, "亡计抽 1 张牌", (h0, len(b3.players[0].hand)))
    check(any("[death]" in x["text"] for x in b3.log), "死亡结算走了 death 脚本")


# ---------------------------------------------------------------- 7. AI 冒烟
def test_ai_smoke():
    print("\n[7] AI 冒烟：带新卡跑完整一局")
    from game.core import ai as AI
    pool = {c["id"]: c for c in CP.build()}
    elites = [c["id"] for c in pool.values()
              if c["country"] == "najia" and c["rarity"] == "elite"]
    filler = [c["id"] for c in pool.values()
              if c["country"] == "najia" and c["rarity"] == "standard"][:30]
    cards0 = (elites * 4 + filler)[:40]
    cards1 = (filler * 3)[:40]
    pool["hq_najia"] = dict(pool["hq_najia"])
    d0 = {"hq": "hq_najia", "main": "najia", "cards": cards0, "allies": [], "minors": []}
    d1 = {"hq": "hq_najia", "main": "najia", "cards": cards1, "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=21, first=0)
    b.start_game()
    rounds = 0
    while b.winner is None and rounds < 60:
        AI.ai_take_turn(b, b.current)
        if b.winner is None:
            b.end_turn()
        rounds += 1
    check(rounds < 60, f"对局在 60 回合内结束（实际 {rounds}）", rounds)
    check(True, "带抉择卡 / 手牌监听卡的对局不崩")


def main():
    test_stats()
    test_su58()
    test_chengang()
    test_zhiliang()
    test_guard_brigade()
    test_su30()
    test_ai_smoke()
    print(f"\n{'=' * 52}\n通过 {PASS} 项，失败 {FAIL} 项\n{'=' * 52}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
