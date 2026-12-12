# -*- coding: utf-8 -*-
"""
【指向】测试 —— 卡面没写「随机」的效果，由玩家点选目标
=========================================================
规则：
  1. 打出手牌后若效果需要指向，先挂起（pending），不结算；
  2. 只有合法目标高亮（candidates），其余半透明，点选后才真正结算；
  3. 场上没有任何合法目标 → 相当于这次部署没写效果，无事发生；
  4. AI / 非交互（测试、回归）自动挑目标，不弹提示。
"""

import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import rules as R          # noqa: E402
from game.core import battle as B         # noqa: E402
from game.core import cardpool as CP      # noqa: E402

PASS = FAIL = 0
POOL = {c["id"]: c for c in CP.build()}
BY_NAME = {}
for c in POOL.values():
    BY_NAME[c["name"]] = c
    if "·" in c["name"]:
        BY_NAME.setdefault(c["name"].split("·", 1)[1], c)


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


def filler(i):
    return {"id": f"t{i}", "name": f"测试兵{i}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": R.UNIT_INFANTRY,
            "unit_type_name": R.unit_type_name(R.UNIT_INFANTRY),
            "cost": 1, "op_cost": 1, "atk": 3, "hp": 6,
            "keywords": [], "params": {}, "text": "", "effects": [],
            "order_effect": None, "cm_trigger": None}


def unit_card(fid, atk, hp, ut=R.UNIT_INFANTRY, **kw):
    return {"id": fid, "name": f"陪测{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": 1, "op_cost": 1,
            "atk": atk, "hp": hp, "keywords": [], "params": {}, "text": "",
            "effects": [], "order_effect": None, "cm_trigger": None, **kw}


def make_battle(interactive=True, kredits=12, seed=11):
    pool = {"hq_najia": dict(POOL["hq_najia"])}
    for i in range(24):
        f = filler(i)
        pool[f["id"]] = f
    d0 = {"hq": "hq_najia", "main": "najia",
          "cards": [f"t{i}" for i in range(20)], "allies": [], "minors": []}
    d1 = {"hq": "hq_najia", "main": "najia",
          "cards": [f"t{i}" for i in range(20)], "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.interactive = interactive
    b.start_game()
    b.players[0].kredits = b.players[0].kredit_max = kredits
    b.players[1].kredits = b.players[1].kredit_max = kredits
    b.players[0].hand = []
    b.players[1].hand = []
    return b


def put(b, pid, card, line, slot):
    u = B.Unit(B._copy_card(card), pid)
    b._place(u, line, slot)
    u.just_deployed = False
    u.moves_left, u.attacks_left = 1, 1
    return u


def give(b, pid, name, idx=0):
    card = B._copy_card(BY_NAME[name])
    b.pool[card["id"]] = card
    b.players[pid].hand.insert(idx, card)
    return card


# ---------------------------------------------------------------- 1. 部署指向
def t_deploy_points_at_damaged():
    print("[部署指向：晨港4师「消灭一个受伤单位」]")
    b = make_battle()
    dmg = put(b, 1, unit_card("d1", 3, 5), B.LINE_FRONT, 1)
    dmg.hp = 3                      # 受伤
    healthy = put(b, 1, unit_card("d2", 3, 5), B.LINE_FRONT, 2)
    give(b, 0, "晨港4师")
    ok, msg = b.deploy(0, 0)
    pd = b.snapshot(0)["pending"]
    check(ok and pd is not None, f"部署后挂起等待指向（{msg}）", msg)
    check(pd["prompt"] == "指向一个受伤单位", f"提示文案：{pd['prompt']}", pd["prompt"])
    check(set(pd["candidates"]) == {dmg.uid}, "只有受伤单位可选（健康单位不在候选）",
          pd["candidates"])
    check(healthy.uid not in pd["candidates"], "未受伤的敌方单位不可指向")
    ok2, _ = b.deploy(0, -1) if False else (True, "")
    check(b.pending is not None, "挂起期间仍处于等待状态")
    ok3, msg3 = b.choose_target(dmg.uid)
    check(ok3 and b.pending is None, f"点选后结算完成（{msg3}）", msg3)
    check(not dmg.alive, "被指向的受伤单位被消灭")
    check(healthy.alive, "未受伤单位没事")
    check(any("晨港4师" in x["text"] for x in b.log), "日志记录了部署效果")


# ---------------------------------------------------------------- 2. 无目标
def t_no_candidate_fizzles():
    print("[无合法目标：效果不触发，无事发生]")
    b = make_battle()
    put(b, 1, unit_card("d1", 3, 5), B.LINE_FRONT, 1)      # 全部满血
    give(b, 0, "晨港4师")
    ok, msg = b.deploy(0, 0)
    check(ok and b.pending is None, "没有候选 → 不进入指向", (ok, msg))
    check(any("没有符合条件的目标" in x["text"] for x in b.log), "日志写明效果未触发",
          [x["text"] for x in b.log][-3:])
    check(len([u for u in b.units_of(0) if u.name.endswith("晨港4师")]) == 1,
          "单位仍然留在场上（只是效果没发生）")
    check(all(u.alive for u in b.units_of(1)), "敌方单位毫发无伤")


# ---------------------------------------------------------------- 3. 可拒绝非法目标
def t_reject_invalid_target():
    print("[只接受高亮目标]")
    b = make_battle()
    dmg = put(b, 1, unit_card("d1", 3, 5), B.LINE_FRONT, 1)
    dmg.hp = 2
    other = put(b, 1, unit_card("d2", 3, 5), B.LINE_FRONT, 3)
    give(b, 0, "晨港4师")
    b.deploy(0, 0)
    ok, msg = b.choose_target(other.uid)
    check(not ok, f"点未受伤单位被拒绝（{msg}）", msg)
    check(b.pending is not None, "仍在等待指向")
    ok2, _ = b.choose_target(dmg.uid)
    check(ok2 and not dmg.alive, "点合法目标后正常结算")


# ---------------------------------------------------------------- 4. 指令指向
def t_order_points():
    print("[指令指向：自动生成的「对一个敌方单位造成 X 点伤害」]")
    b = make_battle()
    tgt = put(b, 1, unit_card("d1", 2, 4), B.LINE_FRONT, 1)
    big = put(b, 1, unit_card("d2", 9, 9), B.LINE_FRONT, 2)
    card = next(c for c in POOL.values()
                if c["kind"] == R.KIND_ORDER
                and (c.get("order_effect") or {}).get("key") == "damage_unit"
                and (c.get("order_effect") or {}).get("param", 0) >= 2)
    give(b, 0, card["name"])
    ok, msg = b.deploy(0, 0)
    pd = b.snapshot(0)["pending"]
    check(pd is not None, f"指令打出后挂起（{msg}）", msg)
    check(pd["prompt"] == "指向一个敌方单位", f"提示：{pd['prompt']}", pd["prompt"])
    check(set(pd["candidates"]) == {tgt.uid, big.uid}, "两个敌方单位都可选")
    b.choose_target(tgt.uid)
    check(tgt.hp == 4 - card["order_effect"]["param"],
          f"伤害落在玩家点的小单位上（4→{tgt.hp}）")
    check(big.hp == 9, "没点的大单位没受伤")


# ---------------------------------------------------------------- 5. AI 自动
def t_ai_auto_picks():
    print("[AI / 非交互：不挂起，自动挑最优目标]")
    b = make_battle(interactive=False)
    dmg = put(b, 1, unit_card("d1", 3, 5), B.LINE_FRONT, 1)
    dmg.hp = 1
    give(b, 0, "晨港4师")
    ok, msg = b.deploy(0, 0)
    check(b.pending is None, "非交互不弹指向")
    check(not dmg.alive, "效果照常结算（自动挑受伤单位）")


# ---------------------------------------------------------------- 6. 阻塞其他操作
def t_blocks_actions():
    print("[挂起期间不能做别的]")
    b = make_battle()
    dmg = put(b, 1, unit_card("d1", 3, 5), B.LINE_FRONT, 1)
    dmg.hp = 2
    give(b, 0, "晨港4师")
    me = put(b, 0, unit_card("m1", 4, 4), B.LINE_FRONT, 4)
    give(b, 0, "晨港4师")
    b.deploy(0, 0)
    ok, msg = b.attack(0, me.uid, dmg.uid)
    check(not ok, f"不能攻击：{msg}", msg)
    ok2, msg2 = b.move(0, me.uid, 0)
    check(not ok2, f"不能移动：{msg2}", msg2)
    b.end_turn()
    check(b.current == 0, "不能结束回合（回合没交给对手）")
    ok3, msg3 = b.deploy(0, 0)
    check(not ok3, f"不能继续出牌：{msg3}", msg3)
    b.choose_target(dmg.uid)
    check(b.pending is None, "结算后可继续操作")


def main():
    t_deploy_points_at_damaged()
    t_no_candidate_fizzles()
    t_reject_invalid_target()
    t_order_points()
    t_ai_auto_picks()
    t_blocks_actions()
    print("\n" + "=" * 60)
    print(f"通过 {PASS} 项，失败 {FAIL} 项")
    print("=" * 60)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
