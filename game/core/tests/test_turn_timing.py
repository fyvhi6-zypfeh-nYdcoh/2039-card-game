# -*- coding: utf-8 -*-
"""
回合时点 —— 「回合结束时」与「回合开始时」
==================================================
设计者定义（原话）：

    回合结束时：在点击回合结束按钮后一瞬间，回合开始之前一瞬间
    回合开始时：回合开始的一瞬间

落到引擎上的精确语义：

    turn_end   归属「刚刚结束回合的玩家」；
               晚于本回合所有操作，早于交给对手、早于对手恢复指挥点 / 动员 / 抽牌；
               本方压制状态在其结算完之后才解除。
    turn_start 归属「即将开始回合的玩家」；
               是本回合最先发生的事，早于恢复指挥点、早于反制到期、早于动员、早于抽牌；
               上一回合的「直到回合结束」临时关键词已在其之前失效。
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


def unit_card(fid, ut, atk, hp, effects=None, name=None):
    return {"id": fid, "name": name or f"陪测{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": 1, "op_cost": 1,
            "atk": atk, "hp": hp, "keywords": [], "params": {}, "text": "",
            "effects": effects or [], "order_effect": None, "cm_trigger": None}


def put(b, pid, card, line, slot, ready=True):
    u = B.Unit(B._copy_card(card), pid)
    b._place(u, line, slot)
    if ready:
        u.just_deployed = False
        u.moves_left, u.attacks_left = 1, 1
        u.has_acted_ever = True
    return u


def make_battle(seed=11, kredits=None):
    pool = {"hq_wuhei": dict(hq_card())}
    for f in fillers():
        pool[f["id"]] = f
    d0 = {"hq": "hq_wuhei", "main": "wuhei", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    d1 = {"hq": "hq_wuhei", "main": "wuhei", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    if kredits is not None:
        b.players[0].kredits = b.players[0].kredit_max = kredits
        b.players[1].kredits = b.players[1].kredit_max = kredits
    return b


class Spy:
    """拦截 E.fire_all，记录每次全场触发时的瞬时战况。"""

    def __init__(self, watch=None):
        self.calls = []
        self.watch = watch or []          # [(label, 取值函数)]
        self._orig = E.fire_all

    def __enter__(self):
        def spy(bt, pid, trigger, *a, **kw):
            p = bt.players[pid]
            rec = {"trigger": trigger, "pid": pid, "current": bt.current,
                   "turn": bt.turn, "hand": len(p.hand), "kredits": p.kredits}
            for label, fn in self.watch:
                rec[label] = fn(bt)
            self.calls.append(rec)
            return self._orig(bt, pid, trigger, *a, **kw)
        E.fire_all = spy
        return self

    def __exit__(self, *exc):
        E.fire_all = self._orig
        return False

    def only(self, trigger):
        return [c for c in self.calls if c["trigger"] == trigger]


# ---------------------------------------------------------------- 1. 时点与顺序
def test_order_and_owner():
    print("\n[1] 时点归属与先后顺序（点击结束回合 → 对手回合开始）")
    b = make_battle()
    with Spy() as sp:
        b.end_turn()
    te = sp.only("turn_end")
    ts = sp.only("turn_start")

    check(len(te) == 1, "回合结束时只触发一次", te)
    check(len(ts) == 1, "回合开始时只触发一次", ts)
    if not te or not ts:
        return
    check(te[0]["pid"] == 0 and te[0]["current"] == 0,
          "回合结束时归属「刚结束回合的玩家0」，且尚未交给对手", te[0])
    check(te[0]["turn"] == 1, "回合结束时仍在本回合的回合数内（turn=1）", te[0])
    check(ts[0]["pid"] == 1 and ts[0]["current"] == 1,
          "回合开始时归属「即将开始回合的玩家1」", ts[0])
    check(ts[0]["turn"] == 2, "回合开始时已是新回合（turn=2）", ts[0])

    seq = [c["trigger"] for c in sp.calls]
    check(seq.index("turn_end") < seq.index("turn_start"),
          "回合结束时严格早于回合开始时", seq)

    # 回合开始时：早于恢复指挥点、早于抽牌
    check(ts[0]["kredits"] == 0 and b.players[1].kredits == 1,
          "回合开始时早于恢复指挥点（触发瞬间 0，之后补到 1）",
          (ts[0]["kredits"], b.players[1].kredits))
    check(ts[0]["hand"] == 5 and len(b.players[1].hand) == 6,
          "回合开始时早于抽牌（触发瞬间后手 5 张，之后抽到 6 张）",
          (ts[0]["hand"], len(b.players[1].hand)))

    # 日志顺序：回合结束 → 第 2 回合
    texts = [x["text"] for x in b.log]
    i_end = next((i for i, t in enumerate(texts) if "回合结束" in t), -1)
    i_turn2 = next((i for i, t in enumerate(texts) if "第 2 回合" in t), -1)
    check(i_end >= 0 and i_turn2 >= 0 and i_end < i_turn2,
          "日志里「玩家0 回合结束」排在「第 2 回合」之前", (i_end, i_turn2))


# ---------------------------------------------------------------- 2. 归属隔离
def test_owner_isolation():
    print("\n[2] 谁在回合就触发谁：对手的同名时点不会交叉触发")
    end_buff = [{"trigger": "turn_end",
                 "steps": [{"op": "buff", "target": "self", "atk": 2, "hp": 0}]}]
    start_buff = [{"trigger": "turn_start",
                   "steps": [{"op": "buff", "target": "self", "atk": 1, "hp": 0}]}]
    b = make_battle(kredits=12)
    a = put(b, 0, unit_card("a", R.UNIT_INFANTRY, 2, 5, end_buff + start_buff),
            B.LINE_P0_SUPPORT, 0)
    e = put(b, 1, unit_card("e", R.UNIT_INFANTRY, 2, 5, end_buff + start_buff),
            B.LINE_FRONT, 0)

    a0, e0 = a.atk, e.atk
    b.end_turn()                       # 玩家0 回合结束 → 玩家1 回合开始
    check(a.atk == a0 + 2, "我方回合结束时：我方单位吃 +2 攻", a.atk)
    check(e.atk == e0 + 1,
          "我方回合结束时：敌方单位不吃回合结束（+1 全来自它自己的回合开始）", e.atk)
    check(a.atk == a0 + 2 and not (a.atk == a0 + 3),
          "敌方回合开始时：我方回合开始效果不触发（a 没有 +1）", a.atk)

    b.end_turn()                       # 玩家1 回合结束 → 玩家0 回合开始
    check(e.atk == e0 + 1 + 2, "敌方回合结束时：敌方单位吃 +2 攻", e.atk)
    check(a.atk == a0 + 2 + 1, "回到我方回合开始时：我方单位吃 +1 攻", a.atk)


# ---------------------------------------------------------------- 3. 回合结束时抽牌
def test_turn_end_draw():
    print("\n[3] 回合结束时抽牌：归我方，且早于对手的一切动作")
    b = make_battle(kredits=12)
    put(b, 0, unit_card("d", R.UNIT_INFANTRY, 2, 5,
                        [{"trigger": "turn_end", "steps": [{"op": "draw", "n": 2}]}]),
        B.LINE_P0_SUPPORT, 0)
    h0, h1 = len(b.players[0].hand), len(b.players[1].hand)
    b.end_turn()
    check(len(b.players[0].hand) == h0 + 2, "我方回合结束时抽 2 张", len(b.players[0].hand))
    check(len(b.players[1].hand) == h1 + 1,
          "对手只因自己回合开始抽 1 张（未被我方回合结束影响）", len(b.players[1].hand))


# ---------------------------------------------------------------- 4. 压制解除晚于回合结束
def test_suppress_after_turn_end():
    print("\n[4] 压制解除发生在回合结束效果结算完之后")
    b = make_battle(kredits=12)
    u = put(b, 0, unit_card("s", R.UNIT_INFANTRY, 2, 5), B.LINE_P0_SUPPORT, 0)
    u.suppressed = True
    with Spy(watch=[("sup", lambda bt: u.suppressed)]) as sp:
        b.end_turn()
    te = sp.only("turn_end")
    check(bool(te) and te[0]["sup"] is True, "回合结束时触发瞬间，压制仍在", te)
    check(u.suppressed is False, "回合结束效果结算完后压制解除", u.suppressed)


# ---------------------------------------------------------------- 5. 临时关键词失效早于回合开始
def test_temp_keyword_before_turn_start():
    print("\n[5]「直到回合结束」的临时关键词，在回合开始时之前就已失效")
    b = make_battle(kredits=12)
    u = put(b, 0, unit_card("k", R.UNIT_INFANTRY, 2, 5), B.LINE_P0_SUPPORT, 0)
    u.keywords.append(R.KW_SHOCK)
    u.temp_keywords.append((R.KW_SHOCK, b.turn))
    with Spy(watch=[("shock", lambda bt: R.KW_SHOCK in u.keywords)]) as sp:
        b.end_turn()          # 玩家0 结束
        b.end_turn()          # 玩家1 结束 → 玩家0 新回合开始
    ts = [c for c in sp.only("turn_start") if c["pid"] == 0]
    check(bool(ts), "回到我方时出现回合开始时触发", ts)
    if ts:
        check(ts[-1]["shock"] is False,
              "回合开始时那一刻，上回合的临时关键词已经被清掉", ts[-1])


# ---------------------------------------------------------------- 6. 回合结束造成的死亡照常结算
def test_turn_end_kill():
    print("\n[6] 回合结束造成的伤害照常触发亡计 / 被消灭时脚本")
    b = make_battle(kredits=12)
    put(b, 0, unit_card("killer", R.UNIT_INFANTRY, 2, 5, [
        {"trigger": "turn_end", "steps": [
            {"op": "damage", "value": 3,
             "target": {"of": "enemies", "pick": "all"}}]}]),
        B.LINE_P0_SUPPORT, 0)
    dead = put(b, 1, unit_card("victim", R.UNIT_INFANTRY, 1, 2, [
        {"trigger": "death", "steps": [{"op": "draw", "n": 1}]}]),
        B.LINE_FRONT, 0)
    h1 = len(b.players[1].hand)
    b.end_turn()
    check(not dead.alive, "回合结束的 3 点伤害消灭了 2 血敌方单位", dead.hp)
    check(any("[death]" in x["text"] for x in b.log),
          "死亡结算走了 death 脚本（日志出现 [death]）")
    check(len(b.players[1].hand) == h1 + 2,
          "亡计抽 1 张 + 对手自己回合开始抽 1 张 = 手牌 +2",
          (h1, len(b.players[1].hand)))


# ---------------------------------------------------------------- 7. 现成卡回归
def test_m2a1_regression():
    print("\n[7] 现成卡回归：无黑·M2A1艾布拉姆斯（友方回合开始时获得冲击）")
    b = make_battle(kredits=12)
    sub = B._copy_card(BY_NAME["M2A1艾布拉姆斯"])
    b.pool[sub["id"]] = sub
    u = put(b, 0, sub, B.LINE_P0_SUPPORT, 0)
    check(R.KW_SHOCK not in u.keywords, "刚上场时没有冲击", u.keywords)
    b.end_turn()          # 玩家1 回合
    check(R.KW_SHOCK not in u.keywords, "敌方回合开始时我方单位不获得冲击", u.keywords)
    b.end_turn()          # 回到玩家0 回合
    check(R.KW_SHOCK in u.keywords, "我方回合开始时获得冲击", u.keywords)


# ---------------------------------------------------------------- 8. 文案 / 术语
def test_text_and_terms():
    print("\n[8] 中文文案与规则术语")
    check(E.TRIGGER_CN.get("turn_end") == "回合结束时",
          "TRIGGER_CN：turn_end = 回合结束时", E.TRIGGER_CN.get("turn_end"))
    check(E.TRIGGER_CN.get("turn_start") == "回合开始时",
          "TRIGGER_CN：turn_start = 回合开始时", E.TRIGGER_CN.get("turn_start"))
    tt = R.TURN_TIMING
    check(tt["turn_end"]["name"] == "回合结束时", "术语：回合结束时", tt["turn_end"]["name"])
    check(tt["turn_start"]["name"] == "回合开始时", "术语：回合开始时", tt["turn_start"]["name"])
    order = tt["order"]
    i_end = next((i for i, s in enumerate(order) if "【回合结束时】" in s), -1)
    i_hand = next((i for i, s in enumerate(order) if "交给对手" in s), -1)
    i_start = next((i for i, s in enumerate(order) if "【回合开始时】" in s), -1)
    i_draw = next((i for i, s in enumerate(order) if "抽 1 张牌" in s), -1)
    check(i_end < i_hand < i_start < i_draw,
          "官方顺序：回合结束 → 交给对手 → 回合开始 → 抽牌", (i_end, i_hand, i_start, i_draw))


def main():
    test_order_and_owner()
    test_owner_isolation()
    test_turn_end_draw()
    test_suppress_after_turn_end()
    test_temp_keyword_before_turn_start()
    test_turn_end_kill()
    test_m2a1_regression()
    test_text_and_terms()
    print(f"\n{'=' * 52}\n通过 {PASS} 项，失败 {FAIL} 项\n{'=' * 52}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
