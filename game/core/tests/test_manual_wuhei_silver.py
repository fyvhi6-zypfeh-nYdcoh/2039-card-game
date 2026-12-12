# -*- coding: utf-8 -*-
"""
无黑 10 张手工银卡（特殊稀有度）—— 端到端验证
==================================================
无黑银卡共 10 个槽位，全部由设计者逐张敲定（前 3 张早期定稿 + 后 7 张 2026-10-29 追加），
自动生成的卡被全部挤出。按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    无黑·为了自由         1k 指令            使一个友方单位 +1/+1；抽一张牌
    无黑·第2军需连        3k2 步兵 2/3       友方额外获得指挥点槽时，抽一张牌
    无黑·第221工兵连      1k1 步兵 烟幕 1/2  友方单位移至前线时，使其 +1 攻击力
    无黑·F-35-2036        7k2 战斗机 5/5     部署：与一个单位战斗，若将其消灭，完全修复本单位
    无黑·逐楼抵抗         4k 指令            随机消灭一个前线单位，压制其相邻单位
    无黑·第20工兵团       1k1 步兵 1/2       友方行动花费≥3 的单位部署时，友方总部 +1 防御力
    无黑·LAV-V2038型防空炮 6k1 火炮 烟幕 3/3  本单位攻击时无视重甲；对抗空军时 +2 攻击力
    无黑·B-A03           3k3 轰炸机 3/3     一回合一次，本单位消灭敌方单位时，-1 行动花费
    无黑·B2-ME           6k3 轰炸机 闪击 7/7 消灭敌方单位时，将其复制加入敌方卡组顶；
                                            部署：本单位本回合无法攻击敌方总部
    无黑·维护线           3k 指令            友方支援阵线全体 +3 防御力；若剩余指挥点≥3，
                                            再使友方全体 -1 行动花费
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
from game.core.tests.test_manual_wuhei import (   # noqa: E402
    POOL, BY_NAME, unit_card, put, make_battle, deploy_subject, _same)

PASS = FAIL = 0


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


WANT = [
    ("为了自由",          dict(cost=1, kind=R.KIND_ORDER)),
    ("第2军需连",         dict(cost=3, op_cost=2, unit_type=R.UNIT_INFANTRY,
                              atk=2, hp=3, keywords=[])),
    ("第221工兵连",       dict(cost=1, op_cost=1, unit_type=R.UNIT_INFANTRY,
                              atk=1, hp=2, keywords=[R.KW_SMOKE])),
    ("F-35-2036",        dict(cost=7, op_cost=2, unit_type=R.UNIT_FIGHTER,
                              atk=5, hp=5, keywords=[])),
    ("逐楼抵抗",          dict(cost=4, kind=R.KIND_ORDER)),
    ("第20工兵团",        dict(cost=1, op_cost=1, unit_type=R.UNIT_INFANTRY,
                              atk=1, hp=2, keywords=[])),
    ("LAV-V2038型防空炮", dict(cost=6, op_cost=1, unit_type=R.UNIT_ARTILLERY,
                              atk=3, hp=3, keywords=[R.KW_SMOKE])),
    ("B-A03",            dict(cost=3, op_cost=3, unit_type=R.UNIT_BOMBER,
                              atk=3, hp=3, keywords=[])),
    ("B2-ME",            dict(cost=6, op_cost=3, unit_type=R.UNIT_BOMBER,
                              atk=7, hp=7, keywords=[R.KW_BLITZ])),
    ("维护线",            dict(cost=3, kind=R.KIND_ORDER)),
]


def use_order(b, name):
    """打出一张指令卡"""
    i = next(k for k, c in enumerate(b.players[0].hand) if _same(c["name"], name))
    ok = b.deploy(0, i)
    assert ok[0], f"指令使用失败：{ok[1]}"
    return ok[1]


def hand_unit(b, cid, ut, atk, hp, op_cost=1, cost=1, slot=None):
    """塞一张自定义单位卡到我方手牌（可指定行动花费）"""
    c = unit_card(cid, ut, atk, hp, name=f"陪测-{cid}")
    c["op_cost"], c["cost"] = op_cost, cost
    b.pool[cid] = c
    b.players[0].hand.append(B._copy_card(c))
    return c


def deploy_by_id(b, cid):
    i = next(k for k, c in enumerate(b.players[0].hand) if c["id"] == cid)
    ok = b.deploy(0, i)
    assert ok[0], f"部署失败：{ok[1]}"
    return ok[1]


def foe(b, i=0):
    return [x for x in b.units_of(1) if not x.is_hq][i]


# ------------------------------------------------------------------ 用例
def t_specs():
    print("[数值核对：十张银卡的费 / 行动费 / 类型 / 身材 / 词条]")
    specs = sorted([c for c in POOL.values()
                    if c["country"] == "wuhei" and c["rarity"] == "special"],
                   key=lambda c: (c["weight"], c["id"]))
    check(len(specs) == 10, f"无黑特殊卡共 10 张（{len(specs)}）")
    manual = [c for c in specs if c.get("manual")]
    check(len(manual) == 10, f"10 个银卡槽位全部为手工指定（{len(manual)}）")
    for name, want in WANT:
        c = next((x for x in specs if _same(x["name"], name)), None)
        if c is None:
            check(False, f"{name} 在无黑银卡槽位内")
            continue
        bad = [f"{k}: {c.get(k)} ≠ {v}" for k, v in want.items() if c.get(k) != v]
        desc = (f"{c['cost']}费 行动{c['op_cost']} "
                f"{c.get('unit_type_name') or '指令'}") if c["kind"] == R.KIND_UNIT \
            else f"{c['cost']}费 指令"
        if c["kind"] == R.KIND_UNIT:
            desc += f" {c['atk']}/{c['hp']}"
        check(not bad, f"{name}：{desc}", bad)
        check(c.get("manual") is True, f"{name} 标记为手工卡")


# ---------------------------------------------------------------- ① 为了自由
def t_for_freedom():
    print("[为了自由：1k 指令，一个友方单位 +1/+1，抽一张牌]")
    b = make_battle("为了自由", allies=[(R.UNIT_INFANTRY, 2, 2)])
    ally = [x for x in b.units_of(0) if not x.is_hq][0]
    a0, h0 = ally.atk, ally.hp
    hand0 = len(b.players[0].hand)
    deck0 = len(b.players[0].deck)
    use_order(b, "为了自由")
    check(ally.atk == a0 + 1 and ally.hp == h0 + 1,
          f"友方单位 {a0}/{h0} → {ally.atk}/{ally.hp}（+1/+1）")
    check(len(b.players[0].deck) == deck0 - 1,
          f"抽了 1 张牌（卡组 {deck0} → {len(b.players[0].deck)}）")
    check(len(b.players[0].hand) == hand0,
          f"打出 1 张又抽 1 张，手牌数不变（{hand0}）")


# ---------------------------------------------------------------- ② 第2军需连
def t_2nd_quartermaster():
    print("[第2军需连：友方额外获得指挥点槽时，抽一张牌]")
    b = make_battle("第2军需连", foes=[(R.UNIT_INFANTRY, 2, 2)])
    u, _ = deploy_subject(b, "第2军需连")
    check((u.atk, u.hp) == (2, 3), f"身材 2/3（{u.atk}/{u.hp}）")
    b.players[0].kredit_max = 6          # 腾出扩张空间（上限 12 已满）
    deck0 = len(b.players[0].deck)
    got = b.player_gain_slot(0, 1)
    check(got == 1, f"扩张 1 个指挥点槽（{got}）")
    check(len(b.players[0].deck) == deck0 - 1,
          f"获得槽位后抽了 1 张牌（卡组 {deck0} → {len(b.players[0].deck)}）")
    # 未部署这张卡时不应触发
    b2 = make_battle(foes=[(R.UNIT_INFANTRY, 2, 2)])
    b2.players[0].kredit_max = 6
    d2 = len(b2.players[0].deck)
    b2.player_gain_slot(0, 1)
    check(len(b2.players[0].deck) == d2, "未部署第2军需连时不抽牌")


# ---------------------------------------------------------------- ③ 第221工兵连
def t_221_engineers():
    print("[第221工兵连：友方单位移至前线时使其 +1 攻击力]")
    b = make_battle("第221工兵连", allies=[(R.UNIT_INFANTRY, 2, 2)])
    u, _ = deploy_subject(b, "第221工兵连")
    check((u.atk, u.hp) == (1, 2), f"身材 1/2（{u.atk}/{u.hp}）")
    check(u.has(R.KW_SMOKE), "带烟幕词条")
    ally = [x for x in b.units_of(0)
            if not x.is_hq and not _same(x.name, "第221工兵连")][0]
    a0 = ally.eff_atk
    ok = b.move(0, ally.uid)
    check(ok[0], f"友方单位移动到前线（{ok[1]}）")
    check(ally.eff_atk == a0 + 1,
          f"移至前线后攻击力 {a0} → {ally.eff_atk}（+1）")
    check(u.eff_atk == 1, "工兵连自身不加成（只加成移动的那个单位）")


# ---------------------------------------------------------------- ④ F-35
def t_f35_fight_and_heal():
    print("[F-35-2036：部署战斗，击杀则完全修复]")
    b = make_battle("F-35-2036", foes=[(R.UNIT_INFANTRY, 2, 2)])
    f = foe(b)                       # 先取引用：它会被战斗消灭而离场
    u, _ = deploy_subject(b, "F-35-2036")
    check((u.atk, u.hp) == (5, 5), f"身材 5/5（{u.atk}/{u.hp}）")
    check(not f.alive, "部署即战斗：2/2 的敌方单位被消灭")
    check(u.hp == 5, f"击杀后完全修复（战斗中被反击到 {u.hp}，修复回满）")

    check(any("完全修复" in l["text"] for l in b.log), "日志记录了完全修复")


def t_f35_no_heal_without_kill():
    print("[F-35-2036：未击杀则不修复]")
    b = make_battle("F-35-2036", foes=[(R.UNIT_INFANTRY, 3, 9)])
    u, _ = deploy_subject(b, "F-35-2036")
    f = foe(b)
    check(f.alive and f.hp == 4, f"敌方 3/9 承受 5 点后存活（{f.hp}）")
    check(u.hp == 2, f"本单位被反击到 {u.hp}，未修复", u.hp)


# ---------------------------------------------------------------- ⑤ 逐楼抵抗
def t_house_to_house():
    print("[逐楼抵抗：随机消灭一个前线单位，压制其相邻单位]")
    b = make_battle("逐楼抵抗", foes=[(R.UNIT_INFANTRY, 2, 2)] * 5)
    front = [x for x in b.lines[B.LINE_FRONT] if x and not x.is_hq and x.owner == 1]
    check(len(front) == 5, f"前线有 5 个敌方单位（{len(front)}）")
    slot_of = {x.uid: x.slot for x in front}     # 离场后 slot 会被置 -1，先记录
    use_order(b, "逐楼抵抗")
    alive = [x for x in front if x.alive]
    check(len(alive) == 4, f"随机消灭了 1 个前线单位（剩 {len(alive)}）")
    dead = [x for x in front if not x.alive][0]
    dslot = slot_of[dead.uid]
    check(0 <= dslot <= 4, f"被消灭的确实是前线单位（原 {dslot + 1} 号位）")
    neighbour = [x for x in front if x.alive and abs(x.slot - dslot) == 1]
    check(len(neighbour) >= 1, "存在相邻单位")
    check(all(x.suppressed for x in neighbour),
          f"相邻单位全部被压制（{[x.suppressed for x in neighbour]}）")
    check(not any(x.can_act_now() for x in neighbour), "被压制单位无法行动")
    far = [x for x in front if x.alive and abs(x.slot - dslot) != 1]
    check(bool(far) and all(not x.suppressed for x in far),
          f"非相邻单位未被压制（{[(x.slot, x.suppressed) for x in far]}）")


# ---------------------------------------------------------------- ⑥ 第20工兵团
def t_engineer_hq_buff():
    print("[第20工兵团：友方行动花费≥3 的单位部署时，总部 +1 防御力]")
    b = make_battle("第20工兵团")
    u, _ = deploy_subject(b, "第20工兵团")
    check((u.atk, u.hp) == (1, 2), f"身材 1/2（{u.atk}/{u.hp}）")
    hq = b.players[0].hq
    h0 = hq.hp
    check(h0 == 20, f"总部初始 {h0} 防御力")

    hand_unit(b, "big1", R.UNIT_INFANTRY, 2, 3, op_cost=3)
    deploy_by_id(b, "big1")
    check(hq.hp == h0 + 1, f"行动花费 3 的单位部署：总部 {h0} → {hq.hp}")
    check(hq.max_hp == 21, f"总部防御力上限同步 +1（{hq.max_hp}）")

    hand_unit(b, "small1", R.UNIT_INFANTRY, 2, 2, op_cost=1)
    deploy_by_id(b, "small1")
    check(hq.hp == h0 + 1, f"行动花费 1 的单位部署：总部不变（{hq.hp}）")

    b._remove(u)
    hand_unit(b, "big2", R.UNIT_INFANTRY, 2, 3, op_cost=4)
    deploy_by_id(b, "big2")
    check(hq.hp == h0 + 1, f"本单位离场后不再触发（{hq.hp}）")


# ---------------------------------------------------------------- ⑦ LAV 防空炮
def t_lav_smoke_spec():
    print("[LAV-V2038型防空炮：6k1 火炮 烟幕 3/3]")
    b = make_battle("LAV-V2038型防空炮")
    u, _ = deploy_subject(b, "LAV-V2038型防空炮")
    check((u.atk, u.hp) == (3, 3), f"身材 3/3（{u.atk}/{u.hp}）")
    check(u.has(R.KW_SMOKE), "带烟幕词条")
    check(u.card.get("pierce_armor") is True, "卡面标记：攻击时无视重甲")
    check(u.card.get("vs_air_atk") == 2, "卡面标记：对抗空军 +2 攻击力")


def t_lav_pierce_armor():
    print("[LAV：本单位攻击时无视重甲]")
    b = make_battle("LAV-V2038型防空炮")
    u, _ = deploy_subject(b, "LAV-V2038型防空炮")
    armored = put(b, 1, {"id": "arm", "name": "重甲兵", "country": "test",
                         "country_name": "测试邦", "tier": "main", "weight": 1.0,
                         "rarity": "standard", "kind": R.KIND_UNIT,
                         "unit_type": R.UNIT_INFANTRY, "unit_type_name": "步兵",
                         "cost": 2, "op_cost": 1, "atk": 1, "hp": 9,
                         "keywords": [R.KW_ARMOR],
                         "params": {R.KW_ARMOR: 2}, "text": "", "effects": [],
                         "order_effect": None, "cm_trigger": None},
                  B.LINE_FRONT, 0)
    u.just_deployed = False
    u.attacks_left = 1
    check(armored.armor() == 2, f"目标重甲 2（{armored.armor()}）")
    ok = b.attack(0, u.uid, armored.uid)
    check(ok[0], f"攻击成功（{ok[1]}）")
    check(armored.hp == 6, f"无视重甲：9 → {armored.hp}（吃满 3 点而非 1 点）")


def t_lav_vs_air():
    print("[LAV：对抗空军时 +2 攻击力（主动攻击与反击都算）]")
    b = make_battle("LAV-V2038型防空炮", foes=[(R.UNIT_FIGHTER, 1, 9)])
    u, _ = deploy_subject(b, "LAV-V2038型防空炮")
    u.just_deployed = False
    u.attacks_left = 1
    f = foe(b)
    b.attack(0, u.uid, f.uid)
    check(f.hp == 4, f"主动攻击空军：3+2=5 点（9 → {f.hp}）")

    # 反击：敌方战斗机主动打 LAV，LAV 还手也应 +2
    b2 = make_battle("LAV-V2038型防空炮", foes=[(R.UNIT_FIGHTER, 1, 9)])
    lav, _ = deploy_subject(b2, "LAV-V2038型防空炮")
    lav.has_acted_ever = True      # 解除烟幕，可被攻击
    g = foe(b2)
    g.just_deployed = False
    g.attacks_left = 1
    b2.players[1].kredits = 12
    b2.current = 1                 # 交给敌方行动
    ok = b2.attack(1, g.uid, lav.uid)
    check(ok[0], f"敌方战斗机攻击 LAV（{ok[1]}）")
    check(g.hp == 4, f"LAV 反击空军同样 +2（9 → {g.hp}）")


# ---------------------------------------------------------------- ⑧ B-A03
def t_ba03_op_cost_down():
    print("[B-A03：一回合一次，击杀后本单位 -1 行动花费]")
    b = make_battle("B-A03", foes=[(R.UNIT_INFANTRY, 1, 1), (R.UNIT_INFANTRY, 1, 1)])
    u, _ = deploy_subject(b, "B-A03")
    check((u.atk, u.hp) == (3, 3), f"身材 3/3（{u.atk}/{u.hp}）")
    check(u.op_cost == 3, f"初始行动花费 3（{u.op_cost}）")
    u.just_deployed = False
    u.attacks_left = 1
    f = foe(b)
    ok = b.attack(0, u.uid, f.uid)
    check(ok[0], f"攻击成功（{ok[1]}）")
    check(not f.alive, "敌方单位被消灭")
    check(u.op_cost == 2, f"击杀后行动花费 3 → {u.op_cost}")

    # 同一回合再击杀一次：一回合一次，不叠加
    b.players[0].kredits = 12
    u.attacks_left = 1
    foes_left = [x for x in b.units_of(1) if x.alive and not x.is_hq]
    if foes_left:
        b.attack(0, u.uid, foes_left[0].uid)
        check(u.op_cost == 2, f"同回合第二次击杀不再降低（仍 {u.op_cost}）")


# ---------------------------------------------------------------- ⑨ B2-ME
def t_b2me_copy_and_no_hq():
    print("[B2-ME：击杀后把复制加入敌方卡组顶；部署回合不能打总部]")
    b = make_battle("B2-ME", foes=[(R.UNIT_INFANTRY, 1, 1)])
    u, _ = deploy_subject(b, "B2-ME")
    check((u.atk, u.hp) == (7, 7), f"身材 7/7（{u.atk}/{u.hp}）")
    check(u.has(R.KW_BLITZ), "带闪击")
    check(not b._can_hit_hq(u), "部署回合无法攻击敌方总部")
    legal = b.legal_targets(0, u.uid)
    check(not any(t["is_hq"] for t in legal), "合法目标中没有敌方总部")
    b.turn += 1                      # 进入下一回合
    check(b._can_hit_hq(u), "下回合恢复可攻击总部")

    b.turn -= 1
    u.just_deployed = False
    u.attacks_left = 1
    deck0 = len(b.players[1].deck)
    f = foe(b)
    fname = f.name
    ok = b.attack(0, u.uid, f.uid)
    check(ok[0], f"攻击成功（{ok[1]}）")
    check(not f.alive, "敌方单位被消灭")
    check(len(b.players[1].deck) == deck0 + 1,
          f"敌方卡组 {deck0} → {len(b.players[1].deck)}（多出一张复制）")
    check(b.players[1].deck and b.players[1].deck[0]["name"] == fname,
          f"卡组顶正是被消灭的「{fname}」",
          b.players[1].deck[0]["name"] if b.players[1].deck else None)


# ---------------------------------------------------------------- ⑩ 维护线
def t_maintenance_line():
    print("[维护线：支援阵线全体 +3 防御力；剩余指挥点≥3 再全体 -1 行动花费]")
    b = make_battle("维护线", allies=[(R.UNIT_INFANTRY, 3, 3),
                                    (R.UNIT_TANK, 2, 2)])
    back = sorted(b.units_of(0), key=lambda x: x.slot)
    check(len(back) == 2, f"我方支援阵线 2 个单位（{len(back)}）")
    hps = [(x.hp, x.max_hp) for x in back]
    ops = [x.op_cost for x in back]
    use_order(b, "维护线")
    check(all(x.hp == h + 3 for x, (h, _) in zip(back, hps)),
          f"支援阵线全体 +3 防御力（{[x.hp for x in back]}）")
    check(all(x.max_hp == m + 3 for x, (_, m) in zip(back, hps)),
          f"防御力上限同步 +3（{[x.max_hp for x in back]}）")
    check(all(x.op_cost == o - 1 for x, o in zip(back, ops)),
          f"剩余指挥点 9≥3：全体行动花费 -1（{[x.op_cost for x in back]}）")


def t_maintenance_line_no_kredits():
    print("[维护线：剩余指挥点不足 3 时不减行动花费]")
    b = make_battle("维护线", allies=[(R.UNIT_INFANTRY, 3, 3)])
    back = b.units_of(0)[0]
    b.players[0].kredits = 3          # 打出后剩余 0
    use_order(b, "维护线")
    check(back.hp == 6, f"防御力照常 +3（{back.hp}）")
    check(back.op_cost == 1, f"剩余指挥点 0<3：行动花费不变（{back.op_cost}）")


# ---------------------------------------------------------------- 卡面文案
def t_card_text():
    print("[卡面文案]")
    texts = {k: BY_NAME[k]["text"] for k, _ in WANT}
    check("+1/+1" in texts["为了自由"] and "抽一张牌" in texts["为了自由"],
          "为了自由 文案")
    check("获得指挥点槽时" in texts["第2军需连"], "第2军需连 文案")
    check("移至前线时" in texts["第221工兵连"]
          and "+1 攻击力" in texts["第221工兵连"], "第221工兵连 文案")
    check("与一个单位战斗" in texts["F-35-2036"]
          and "完全修复" in texts["F-35-2036"], "F-35-2036 文案")
    check("随机消灭一个前线单位" in texts["逐楼抵抗"]
          and "压制其相邻单位" in texts["逐楼抵抗"], "逐楼抵抗 文案")
    check("总部获得 +1 防御力" in texts["第20工兵团"], "第20工兵团 文案")
    check("无视重甲" in texts["LAV-V2038型防空炮"]
          and "对抗空军时具有 +2 攻击力" in texts["LAV-V2038型防空炮"], "LAV 文案")
    check("一回合一次" in texts["B-A03"], "B-A03 文案含「一回合一次」")
    check("复制加入敌方卡组顶" in texts["B2-ME"]
          and "本回合无法攻击敌方总部" in texts["B2-ME"], "B2-ME 文案")
    check("+3 防御力" in texts["维护线"]
          and "剩余指挥点数不小于 3" in texts["维护线"], "维护线 文案")
    for k, _ in WANT:
        check("★" not in texts[k], f"{k} 卡面无 ★ 黑话标记")


def t_ai_smoke():
    print("[AI 冒烟：带新卡对局能正常结束]")
    b = make_battle("B2-ME", foes=[(R.UNIT_INFANTRY, 2, 2)])
    from game.core import ai
    t = 0
    while b.winner is None and t < 120:
        ai.ai_take_turn(b, b.current)
        b.end_turn()
        t += 1
    check(b.winner is not None, f"对局正常结束（{t} 回合，胜者 玩家{b.winner}）")


if __name__ == "__main__":
    t_specs()
    t_for_freedom()
    t_2nd_quartermaster()
    t_221_engineers()
    t_f35_fight_and_heal()
    t_f35_no_heal_without_kill()
    t_house_to_house()
    t_engineer_hq_buff()
    t_lav_smoke_spec()
    t_lav_pierce_armor()
    t_lav_vs_air()
    t_ba03_op_cost_down()
    t_b2me_copy_and_no_hq()
    t_maintenance_line()
    t_maintenance_line_no_kredits()
    t_card_text()
    t_ai_smoke()
    print(f"\n通过 {PASS} / 失败 {FAIL}")
    sys.exit(1 if FAIL else 0)
