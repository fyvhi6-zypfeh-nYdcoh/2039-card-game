# -*- coding: utf-8 -*-
"""
末国 10 张手工银卡（特殊稀有度）—— 端到端验证
==================================================
末国银卡共 10 个槽位，全部由设计者逐张敲定（2026-11-14），
自动生成的卡被全部挤出。按设计者给的数值逐张核对，并验证效果真的在战斗里生效：

    末国·一日之师       4k  指令        消灭一个攻击力不小于 4 的敌方单位（指向）
    末国·单刀直入       3k  指令        压制一个敌方单位；若其具有全场最高攻击力
                                        （并列也算），将其消灭
    末国·电能鱼雷       5k  指令        消灭一个敌方支援阵线单位（指向）
    末国·下海团         5k1 步兵 4/4    部署：随机召集一个白迁空军；开发一张伊希维亚空军
    末国·影2团          2k1 步兵 4/3    部署：随机弃一张牌；若其是具有山地的单位，
                                        本单位获得「山地」
    末国·第2快艇支队     6k1 步兵 2/5    伏击 守护；部署：消灭一个敌方支援阵线单位（指向）
    末国·马基-k2        6k2 战斗机 5/6  对敌方总部造成的伤害翻倍
    末国·进攻殖民地     4k  指令        对一个敌方单位 3 伤；友方全体与总部 +3 防御力
    末国·N2飞鸟         2k1 战斗机 2/2  部署：抽一张牌；友方总部 +1 防御力
    末国·N3秃鹰         4k2 战斗机 3/4  闪击；本单位攻击敌方单位时，将其抑制
另含「山地」词条（KARDS 官方口径）：部署或加入战场时，
友方场上每有一个其他山地单位，获得 +1/+1。
"""

import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import battle as B           # noqa: E402
from game.core import rules as R            # noqa: E402
from game.core import effects as E          # noqa: E402
from game.core.tests.test_manual_wuhei import (  # noqa: E402
    POOL, BY_NAME, unit_card, put, make_battle, _same)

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
    ("一日之师",       dict(cost=4, kind=R.KIND_ORDER)),
    ("单刀直入",       dict(cost=3, kind=R.KIND_ORDER)),
    ("电能鱼雷",       dict(cost=5, kind=R.KIND_ORDER)),
    ("下海团",         dict(cost=5, op_cost=1, unit_type=R.UNIT_INFANTRY,
                            atk=4, hp=4, keywords=[])),
    ("影2团",          dict(cost=2, op_cost=1, unit_type=R.UNIT_INFANTRY,
                            atk=4, hp=3, keywords=[])),
    ("第2快艇支队",     dict(cost=6, op_cost=1, unit_type=R.UNIT_INFANTRY,
                            atk=2, hp=5, keywords=[R.KW_AMBUSH, R.KW_GUARD])),
    ("马基-k2",        dict(cost=6, op_cost=2, unit_type=R.UNIT_FIGHTER,
                            atk=5, hp=6, keywords=[])),
    ("进攻殖民地",     dict(cost=4, kind=R.KIND_ORDER)),
    ("N2飞鸟",         dict(cost=2, op_cost=1, unit_type=R.UNIT_FIGHTER,
                            atk=2, hp=2, keywords=[])),
    ("N3秃鹰",         dict(cost=4, op_cost=2, unit_type=R.UNIT_FIGHTER,
                            atk=3, hp=4, keywords=[R.KW_BLITZ])),
]


def give(b, name, pid=0):
    c = B._copy_card(BY_NAME[name])
    b.pool[c["id"]] = c
    b.players[pid].hand.append(c)
    return c


def use_order(b, name, pid=0):
    i = next(k for k, c in enumerate(b.players[pid].hand) if _same(c["name"], name))
    ok = b.deploy(pid, i)
    assert ok[0], f"指令使用失败：{ok[1]}"
    return ok[1]


def deploy_named(b, name, pid=0):
    i = next(k for k, c in enumerate(b.players[pid].hand) if _same(c["name"], name))
    ok = b.deploy(pid, i)
    assert ok[0], f"部署失败：{ok[1]}"
    u = [x for x in b.units_of(pid) if _same(x.name, name)][0]
    return u, ok[1]


def put_foe_support(b, card, slot=0):
    return put(b, 1, card, B.LINE_P1_SUPPORT, slot)


def put_foe_front(b, card, slot=0):
    return put(b, 1, card, B.LINE_FRONT, slot)


def moguo_air(fid, country, cn, ut=R.UNIT_FIGHTER):
    c = unit_card(fid, ut, 2, 3, name=f"{cn}·陪测{fid}")
    c["country"], c["country_name"] = country, cn
    return c


def mountain_card(fid="mtn1", atk=2, hp=3, name="大累·第57山地步兵营"):
    c = unit_card(fid, R.UNIT_INFANTRY, atk, hp, name=name)
    c["country"], c["country_name"] = "dalei", "大累"
    c["keywords"] = [R.KW_MOUNTAIN]
    return c


# ------------------------------------------------------------------ 1. 数值
def t_specs():
    print("[1] 数值核对：十张银卡的费 / 行动费 / 类型 / 身材 / 词条")
    specs = [c for c in POOL.values()
             if c["country"] == "moguo" and c["rarity"] == "special"]
    check(len(specs) == 10, f"末国特殊卡共 10 张（{len(specs)}）")
    manual = [c for c in specs if c.get("manual")]
    check(len(manual) == 10, f"10 个银卡槽位全部为手工指定（{len(manual)}）")
    for name, want in WANT:
        c = next((x for x in specs if _same(x["name"], name)), None)
        check(c is not None, f"卡池里有「{name}」")
        if not c:
            continue
        ok = all(c.get(k) == v for k, v in want.items())
        check(ok, f"{name} 数值命中 {want}", {k: c.get(k) for k in want})
    check("攻击力不小于" in BY_NAME["一日之师"]["text"], "一日之师 卡面含攻≥4 条件")
    check("全场最高攻击力" in BY_NAME["单刀直入"]["text"], "单刀直入 卡面含最高攻条件")
    check("支援阵线" in BY_NAME["电能鱼雷"]["text"], "电能鱼雷 卡面含支援阵线")
    check("白迁空军" in BY_NAME["下海团"]["text"], "下海团 卡面含白迁空军")
    check("山地" in BY_NAME["影2团"]["text"], "影2团 卡面含山地")
    check("翻倍" in BY_NAME["马基-k2"]["text"], "马基-k2 卡面含伤害翻倍")
    check("抑制" in BY_NAME["N3秃鹰"]["text"], "N3秃鹰 卡面含抑制")
    check(BY_NAME["N3秃鹰"]["damage_mul"] is None, "N3秃鹰 无伤害倍率字段")


# ------------------------------------------------------------------ 2. 山地词条
def t_mountain():
    print("\n[2] 山地词条：部署/召集时按队友数 +1/+1（KARDS 官方口径）")
    # 生成池里卡名带「山地」的自动带词条
    mtn = [c for c in POOL.values() if "mountain" in (c.get("keywords") or [])]
    check(len(mtn) >= 1, f"生成池里有山地单位（{len(mtn)} 张）")
    check(all("山地" in c["name"] for c in mtn), "山地词条只出现在名字带山地的卡上")

    # 部署路径：第一个无加成，第二个 +1/+1，第三个 +2/+2
    b = make_battle()
    b.players[0].hand.clear()
    cards = [mountain_card(f"m{i}", 2, 3, name=f"大累·山地{i}营") for i in range(3)]
    for i, c in enumerate(cards):
        b.players[0].hand.append(B._copy_card(c))
        b.pool[c["id"]] = c
    u0, _ = deploy_named(b, "大累·山地0营")
    check(u0.atk == 2 and u0.hp == 3, "首个山地单位没有队友，不加成", (u0.atk, u0.hp))
    u1, _ = deploy_named(b, "大累·山地1营")
    check(u1.atk == 3 and u1.hp == 4, "第二个山地单位 +1/+1", (u1.atk, u1.hp))
    u2, _ = deploy_named(b, "大累·山地2营")
    check(u2.atk == 4 and u2.hp == 5, "第三个山地单位 +2/+2", (u2.atk, u2.hp))

    # 召集路径同样吃加成
    b2 = make_battle()
    c = mountain_card("ms", 2, 3, name="大累·山地召营")
    b2.pool[c["id"]] = c
    u3 = b2.summon(0, B._copy_card(c))
    check(u3.atk == 2 and u3.hp == 3, "召集的第一个山地单位不加成", (u3.atk, u3.hp))
    u4 = b2.summon(0, B._copy_card(c))
    check(u4.atk == 3 and u4.hp == 4, "召集的第二个山地单位 +1/+1", (u4.atk, u4.hp))

    # 被抑制的山地队友不算数
    b3 = make_battle()
    b3.pool[c["id"]] = c
    u5 = b3.summon(0, B._copy_card(c))
    steps(b3, 0, [{"op": "inhibit", "target": "self"}], source=u5)
    check(u5.inhibited, "前置：第一个山地单位被抑制")
    u6 = b3.summon(0, B._copy_card(c))
    check(u6.atk == 2 and u6.hp == 3, "被抑制的山地队友不计入加成", (u6.atk, u6.hp))

    # 敌方山地单位不算友方队友
    b4 = make_battle()
    c2 = mountain_card("mf", 2, 3, name="敌国·山地营")
    c2["country"] = "test2"
    b4.pool[c2["id"]] = c2
    put(b4, 1, c2, B.LINE_FRONT, 0)
    u7 = b4.summon(0, B._copy_card(c))
    check(u7.atk == 2 and u7.hp == 3, "敌方山地单位不算队友", (u7.atk, u7.hp))


def steps(b, pid, lst, source=None):
    ctx = {"pid": pid, "source": source, "rng": b.rng}
    return E.run_steps(b, ctx, lst)


# ------------------------------------------------------------------ 3. 一日之师
def t_master():
    print("\n[3] 一日之师：指向消灭攻击力不小于 4 的敌方单位")
    b = make_battle()
    give(b, "一日之师")
    big = put_foe_front(b, unit_card("foe_big", R.UNIT_INFANTRY, 4, 4))
    small = put_foe_support(b, unit_card("foe_small", R.UNIT_INFANTRY, 2, 5))
    use_order(b, "一日之师")
    check(not big.alive, "攻击力 4 的单位被消灭")
    check(small.alive, "攻击力 2 的单位不在候选内，存活")

    # 场上没有攻≥4 的敌方单位 → 指令落空
    b2 = make_battle()
    give(b2, "一日之师")
    put_foe_front(b2, unit_card("foe_w", R.UNIT_INFANTRY, 3, 3))
    msg = use_order(b2, "一日之师")
    check("没有符合条件的目标" in msg or "无事发生" in msg,
          "无合法目标时指令落空", msg)


# ------------------------------------------------------------------ 4. 单刀直入
def t_thrust():
    print("\n[4] 单刀直入：压制；若其具有全场最高攻击力（并列也算）→ 消灭")
    # 场上唯一单位 → 压制 + 消灭
    b = make_battle()
    give(b, "单刀直入")
    foe = put_foe_front(b, unit_card("foe_a", R.UNIT_INFANTRY, 7, 7))
    use_order(b, "单刀直入")
    check(not foe.alive, "唯一目标具有全场最高攻，被消灭")

    # 目标攻最高但比另一个低 → 只压制不消灭
    b2 = make_battle()
    give(b2, "单刀直入")
    a = put_foe_front(b2, unit_card("foe_a", R.UNIT_INFANTRY, 7, 7))     # 指向（总分高）
    c = put_foe_support(b2, unit_card("foe_c", R.UNIT_INFANTRY, 8, 1))   # 攻更高
    use_order(b2, "单刀直入")
    check(a.alive and a.suppressed, "7/7 被压制但攻不是全场最高，存活", (a.suppressed, a.hp))
    check(c.alive and not c.suppressed, "8/1 不在指向范围外未被波及")

    # 并列最高 → 也消灭
    b3 = make_battle()
    give(b3, "单刀直入")
    d = put_foe_front(b3, unit_card("foe_d", R.UNIT_INFANTRY, 8, 8))     # 总分高被指向
    put_foe_support(b3, unit_card("foe_e", R.UNIT_INFANTRY, 8, 1))
    use_order(b3, "单刀直入")
    check(not d.alive, "并列最高攻（8）的目标也被消灭")


# ------------------------------------------------------------------ 5. 电能鱼雷
def t_torpedo():
    print("\n[5] 电能鱼雷：消灭一个敌方支援阵线单位")
    b = make_battle()
    give(b, "电能鱼雷")
    sup = put_foe_support(b, unit_card("foe_sup", R.UNIT_INFANTRY, 4, 4))
    frt = put_foe_front(b, unit_card("foe_frt", R.UNIT_INFANTRY, 5, 5))
    use_order(b, "电能鱼雷")
    check(not sup.alive, "敌方支援阵线单位被消灭")
    check(frt.alive, "前线单位不受影响")

    # 敌方支援线没单位 → 落空
    b2 = make_battle()
    give(b2, "电能鱼雷")
    put_foe_front(b2, unit_card("foe_x", R.UNIT_INFANTRY, 5, 5))
    msg = use_order(b2, "电能鱼雷")
    check("没有符合条件" in msg or "无事发生" in msg, "敌方支援线空 → 指令落空", msg)


# ------------------------------------------------------------------ 6. 下海团
def t_amphibious():
    print("\n[6] 下海团：随机召集白迁空军 + 开发伊希维亚空军")
    b = make_battle()
    bq = moguo_air("bq_f", "baqian", "白迁")
    yx = moguo_air("yx_f", "yixiwei", "伊希维亚", R.UNIT_BOMBER)
    b.pool[bq["id"]] = bq
    b.pool[yx["id"]] = yx
    b.players[0].hand.clear()
    give(b, "下海团")
    hq0_len = len(b.players[0].hand)
    u, _ = deploy_named(b, "下海团")
    summoned = [x for x in b.units_of(0) if x is not u]
    check(len(summoned) == 1 and summoned[0].card["country"] == "baqian"
          and summoned[0].unit_type in (R.UNIT_FIGHTER, R.UNIT_BOMBER),
          "随机召集了一个白迁空军到支援阵线",
          [(x.name, x.card["country"]) for x in summoned])
    check(len(b.players[0].hand) == hq0_len, "开发出的伊希维亚空军进手牌（净牌数不变）")
    got = [c for c in b.players[0].hand if c.get("country") == "yixiwei"
           and c.get("unit_type") in (R.UNIT_FIGHTER, R.UNIT_BOMBER)]
    check(len(got) == 1, "手牌里有伊希维亚空军（开发）", [c["name"] for c in got])


# ------------------------------------------------------------------ 7. 影2团
def t_shadow2():
    print("\n[7] 影2团：随机弃牌；弃到山地单位则获得「山地」")
    # 弃到山地单位 → 获得「山地」
    b = make_battle()
    b.players[0].hand.clear()
    b.players[0].hand.append(mountain_card("mtn_hand", 2, 3))
    give(b, "影2团")
    check(len(b.players[0].hand) == 2, "前置：手牌只有山地单位与影2团")
    u, _ = deploy_named(b, "影2团")
    check(len(b.players[0].hand) == 0, "部署后手牌被弃光（随机弃 1 张）")
    check(u.has(R.KW_MOUNTAIN), "弃到山地单位 → 影2团获得「山地」")

    # 弃到非山地单位 → 不获得
    b2 = make_battle()
    b2.players[0].hand.clear()
    b2.players[0].hand.append(unit_card("plain", R.UNIT_TANK, 3, 3))
    give(b2, "影2团")
    u2, _ = deploy_named(b2, "影2团")
    check(not u2.has(R.KW_MOUNTAIN), "弃到普通单位 → 不获得「山地」")

    # 获得的「山地」是词条本体：后续友方山地单位部署时把它算队友
    b3 = make_battle()
    b3.players[0].hand.clear()
    b3.players[0].hand.append(mountain_card("mtn_h2", 2, 3))
    give(b3, "影2团")
    u3, _ = deploy_named(b3, "影2团")
    c = mountain_card("mtn_next", 2, 3, name="大累·山地后营")
    b3.pool[c["id"]] = c
    b3.players[0].hand.append(B._copy_card(c))
    u4, _ = deploy_named(b3, "大累·山地后营")
    check(u4.atk == 3 and u4.hp == 4, "影2团（已获山地）算作山地队友", (u4.atk, u4.hp))


# ------------------------------------------------------------------ 8. 第2快艇支队
def t_gunboat():
    print("\n[8] 第2快艇支队：部署消灭一个敌方支援阵线单位")
    b = make_battle()
    b.players[0].hand.clear()
    give(b, "第2快艇支队")
    sup = put_foe_support(b, unit_card("foe_s1", R.UNIT_INFANTRY, 4, 4))
    frt = put_foe_front(b, unit_card("foe_s2", R.UNIT_INFANTRY, 6, 6))
    u, _ = deploy_named(b, "第2快艇支队")
    check(u.alive and u.atk == 2 and u.hp == 5, "快艇支队本体 2/5 部署成功")
    check(u.has(R.KW_AMBUSH) and u.has(R.KW_GUARD),
          "具有伏击和守护")
    check(not sup.alive, "敌方支援阵线单位被消灭")
    check(frt.alive, "前线单位不受影响")

    # 伏击：首次被攻击先手反击——1/2 敌兵来攻，先吃 2 点反击阵亡，快艇毫发无伤
    amb = put_foe_front(b, unit_card("amb1", R.UNIT_INFANTRY, 1, 2), 1)
    b.current = 1
    ok, msg = b.attack(1, amb.uid, u.uid)
    check(ok, "敌方发起攻击", msg)
    check(not amb.alive, "伏击先手反击 2 点，击杀 1/2 攻击者")
    check(u.hp == 5, "攻击者被伏击击杀，快艇支队不受伤害", u.hp)


# ------------------------------------------------------------------ 9. 马基-k2
def t_makki():
    print("\n[9] 马基-k2：对敌方总部伤害翻倍")
    b = make_battle()
    b.players[0].hand.clear()
    give(b, "马基-k2")
    u, _ = deploy_named(b, "马基-k2")
    u.refresh_turn()                      # 无闪击：模拟下回合开始再攻击
    hq = b.players[1].hq
    hq0 = hq.hp
    ok, msg = b.attack(0, u.uid, target_hq=True)
    check(ok, "攻击敌方总部成功", msg)
    check(hq.hp == hq0 - 10, "总部受到双倍伤害（5×2=10）", (hq0, hq.hp))

    # 攻击单位不翻倍
    b2 = make_battle()
    b2.players[0].hand.clear()
    give(b2, "马基-k2")
    u2, _ = deploy_named(b2, "马基-k2")
    u2.refresh_turn()
    foe = put_foe_front(b2, unit_card("foe_m", R.UNIT_INFANTRY, 0, 9))
    hp0 = foe.hp
    ok, msg = b2.attack(0, u2.uid, foe.uid)
    check(ok, "攻击敌方单位成功", msg)
    check(foe.hp == hp0 - 5, "对单位只造成 5 点（不翻倍）", (hp0, foe.hp))

    # 被抑制后翻倍停摆
    b3 = make_battle()
    b3.players[0].hand.clear()
    give(b3, "马基-k2")
    u3, _ = deploy_named(b3, "马基-k2")
    u3.refresh_turn()
    steps(b3, 0, [{"op": "inhibit", "target": "self"}], source=u3)
    hq3 = b3.players[1].hq.hp
    b3.attack(0, u3.uid, target_hq=True)
    check(b3.players[1].hq.hp == hq3 - 5,
          "抑制后对总部只造成 5 点（效果停摆）", (hq3, b3.players[1].hq.hp))


# ------------------------------------------------------------------ 10. 进攻殖民地
def t_colony():
    print("\n[10] 进攻殖民地：3 点指向伤害 + 友方全体与总部 +3 防御力")
    b = make_battle(allies=[(R.UNIT_INFANTRY, 2, 3), (R.UNIT_TANK, 1, 2)])
    give(b, "进攻殖民地")
    foe = put_foe_front(b, unit_card("foe_c1", R.UNIT_INFANTRY, 2, 5))
    hq0 = b.players[0].hq.hp
    u1 = [x for x in b.units_of(0) if x.atk == 2][0]
    u2 = [x for x in b.units_of(0) if x.atk == 1][0]
    h1, h2 = u1.hp, u2.hp
    use_order(b, "进攻殖民地")
    check(foe.hp == 2, "敌方单位受到 3 点伤害（5→2）", foe.hp)
    check(u1.atk == 2 and u1.hp == h1 + 3, "友方单位1 获得 +3 防御力（攻击力不变）",
          (u1.atk, u1.hp))
    check(u2.hp == h2 + 3, "友方单位2 获得 +3 防御力", (u2.atk, u2.hp))
    check(b.players[0].hq.hp == hq0 + 3, "友方总部获得 +3 防御力",
          (hq0, b.players[0].hq.hp))


# ------------------------------------------------------------------ 11. N2飞鸟
def t_n2():
    print("\n[11] N2飞鸟：部署抽一张牌 + 友方总部 +1 防御力")
    b = make_battle()
    b.players[0].hand.clear()
    give(b, "N2飞鸟")
    fill = unit_card("fill1", R.UNIT_INFANTRY, 1, 1)
    b.players[0].deck.append(fill)
    hq0 = b.players[0].hq.hp
    mx0 = b.players[0].hq.max_hp
    u, _ = deploy_named(b, "N2飞鸟")
    check(len(b.players[0].hand) == 1, "部署后抽到 1 张牌", len(b.players[0].hand))
    check(b.players[0].hq.hp == hq0 + 1 and b.players[0].hq.max_hp == mx0 + 1,
          "友方总部 +1 防御力（上限同步抬高）",
          (hq0, b.players[0].hq.hp, mx0, b.players[0].hq.max_hp))


# ------------------------------------------------------------------ 12. N3秃鹰
def t_n3():
    print("\n[12] N3秃鹰：攻击敌方单位时将其抑制；打总部不抑制")
    b = make_battle()
    b.players[0].hand.clear()
    give(b, "N3秃鹰")
    u, _ = deploy_named(b, "N3秃鹰")
    foe = put_foe_front(b, unit_card("foe_n3", R.UNIT_INFANTRY, 9, 9))
    ok, msg = b.attack(0, u.uid, foe.uid)
    check(ok, "攻击敌方单位成功", msg)
    check(foe.inhibited, "被攻击的敌方单位被抑制")
    check(foe.hp == 6, "敌方单位受到 3 点伤害（9→6）", foe.hp)

    # 打总部 → 不抑制任何单位
    b2 = make_battle()
    b2.players[0].hand.clear()
    give(b2, "N3秃鹰")
    u2, _ = deploy_named(b2, "N3秃鹰")
    foe2 = put_foe_front(b2, unit_card("foe_n3b", R.UNIT_INFANTRY, 9, 9))
    ok, msg = b2.attack(0, u2.uid, target_hq=True)
    check(ok, "攻击敌方总部成功", msg)
    check(not foe2.inhibited, "攻击总部时没有单位被抑制")

    # 闪击词条：部署当回合即可行动（上面两次攻击已验证，这里显式断言）
    check(u.has(R.KW_BLITZ), "N3秃鹰 带闪击词条")

    # 被抑制的 N3秃鹰 攻击不触发抑制
    b3 = make_battle()
    b3.players[0].hand.clear()
    give(b3, "N3秃鹰")
    u3, _ = deploy_named(b3, "N3秃鹰")
    steps(b3, 0, [{"op": "inhibit", "target": "self"}], source=u3)
    foe3 = put_foe_front(b3, unit_card("foe_n3c", R.UNIT_INFANTRY, 9, 9))
    b3.attack(0, u3.uid, foe3.uid)
    check(not foe3.inhibited, "被抑制的秃鹰攻击不抑制目标")


# ------------------------------------------------------------------ 主流程
def main():
    t_specs()
    t_mountain()
    t_master()
    t_thrust()
    t_torpedo()
    t_amphibious()
    t_shadow2()
    t_gunboat()
    t_makki()
    t_colony()
    t_n2()
    t_n3()
    print("\n" + "=" * 60)
    global PASS, FAIL
    print(f"末国银卡测试：通过 {PASS} / 失败 {FAIL}")
    print("=" * 60)
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
