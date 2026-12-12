# -*- coding: utf-8 -*-
"""
抑制（inhibit）机制
==================================================
设计者定义（原话）：

    抑制 = 一个单位身上的所有效果与加成全部去掉：
    攻击力 / 防御上限 / 行动花费回到卡面数值，光环停摆（自己不发、也不吃），
    效果脚本不再触发；已损失的血量不回复。

KARDS 官方口径（官网补丁说明，用户指示对齐）：

    被抑制的单位失去所有关键词和能力，并重置攻击力和防御力。
    被抑制单位返回手中后，将失去抑制状态。
    → 含卡面自带的守护 / 烟幕 / 伏击 / 重甲 / 闪击等全部失去；
      返回手牌重新部署后恢复正常。

设计者给的两个血量示例（断言核心）：

    例一：卡面 2/2 的单位剩 2/1 时获得 +1/+2 变成 3/3，再抑制 → 2/1
          （当前血量高于卡面上限：扣掉增益带来的血量 2）
    例二：抑制前先被增益再被打到 3/2，再抑制 → 2/2
          （当前血量不高于卡面上限：保持当前血量——那 1 点伤害吃掉的是增益血量）

血量模型推论（由例二导出）：伤害与减益优先消耗「增益带来的血量」，
所以引擎在每次受伤 / 减益时同步扣减 hp_buff。

抑制 ≠ 压制：压制只挡移动 / 攻击（一个回合），抑制去效果与加成（持续到单位离场）。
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


def unit_card(fid, ut, atk, hp, effects=None, keywords=None, aura=None,
              op_cost=1, name=None):
    return {"id": fid, "name": name or f"陪测{fid}", "country": "test",
            "country_name": "测试邦", "tier": "main", "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": 1,
            "op_cost": op_cost, "atk": atk, "hp": hp,
            "keywords": list(keywords or []), "params": {}, "aura": aura,
            "text": "", "effects": effects or [],
            "order_effect": None, "cm_trigger": None}


def put(b, pid, card, line, slot, ready=True):
    u = B.Unit(B._copy_card(card), pid)
    b._place(u, line, slot)
    if ready:
        u.just_deployed = False
        u.moves_left, u.attacks_left = 1, 1
        u.has_acted_ever = True
    return u


def make_battle(seed=21):
    pool = {"hq_wuhei": dict(hq_card())}
    for f in fillers():
        pool[f["id"]] = f
    d0 = {"hq": "hq_wuhei", "main": "wuhei", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    d1 = {"hq": "hq_wuhei", "main": "wuhei", "cards": [f"t{i}" for i in range(20)],
          "allies": [], "minors": []}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    b.players[0].kredits = b.players[0].kredit_max = 12
    b.players[1].kredits = b.players[1].kredit_max = 12
    return b


ENEMY_ALL = {"of": "enemies", "pick": "all"}


def steps(b, pid, ops, source=None):
    ctx = {"pid": pid, "source": source, "rng": b.rng, "trigger": "test"}
    return E.run_steps(b, ctx, ops)


def inhibit_enemies(b, pid=0):
    steps(b, pid, [{"op": "inhibit", "target": ENEMY_ALL}])


# ------------------------------------------------- 1. 设计者的两个血量示例
def test_hp_examples():
    print("\n[1] 设计者给定的两个血量示例")

    # 例一：2/2 剩 2/1 → +1/+2 变 3/3 → 抑制 → 2/1
    b = make_battle()
    u = put(b, 1, unit_card("x1", R.UNIT_INFANTRY, 2, 2), B.LINE_FRONT, 0)
    b._direct_damage(u, 1)
    check(u.hp == 1, "例一前置：2/2 受 1 伤剩 2/1", u.hp)
    steps(b, 0, [{"op": "buff", "target": ENEMY_ALL, "atk": 1, "hp": 2}])
    check(u.atk == 3 and u.hp == 3 and u.max_hp == 4,
          "例一前置：+1/+2 后为 3/3（上限 4）", (u.atk, u.hp, u.max_hp))
    inhibit_enemies(b)
    check(u.inhibited, "例一：单位进入抑制状态")
    check(u.atk == 2 and u.hp == 1 and u.max_hp == 2,
          "例一：抑制后回到 2/1（扣掉增益血量，已损失的血量不回复）",
          (u.atk, u.hp, u.max_hp))

    # 例二：2/2 → +1/+1 变 3/3 → 受 1 伤剩 3/2 → 抑制 → 2/2
    b2 = make_battle()
    v = put(b2, 1, unit_card("x2", R.UNIT_INFANTRY, 2, 2), B.LINE_FRONT, 0)
    steps(b2, 0, [{"op": "buff", "target": ENEMY_ALL, "atk": 1, "hp": 1}])
    check(v.atk == 3 and v.hp == 3, "例二前置：+1/+1 后为 3/3", (v.atk, v.hp))
    b2._direct_damage(v, 1)
    check(v.hp == 2, "例二前置：受 1 伤剩 3/2", v.hp)
    inhibit_enemies(b2)
    check(v.atk == 2 and v.hp == 2 and v.max_hp == 2,
          "例二：抑制后为 2/2（那 1 点伤害吃的是增益血量，当前血量保持）",
          (v.atk, v.hp, v.max_hp))

    # 模型推论：增益血量被伤害优先消耗
    # 2/2 → +0/+3（5 血，其中 3 点是增益）→ 受 2 伤（吃掉 2 点增益血）→ 抑制 → 2/2
    b3 = make_battle()
    w = put(b3, 1, unit_card("x3", R.UNIT_INFANTRY, 2, 2), B.LINE_FRONT, 0)
    steps(b3, 0, [{"op": "buff", "target": ENEMY_ALL, "atk": 0, "hp": 3}])
    b3._direct_damage(w, 2)
    check(w.hp == 3, "推论前置：+0/+3 后受 2 伤剩 5-2=3", w.hp)
    inhibit_enemies(b3)
    check(w.atk == 2 and w.hp == 2 and w.max_hp == 2,
          "推论：伤害先吃增益血，抑制只扣剩下的 1 点增益血 → 2/2",
          (w.atk, w.hp, w.max_hp))

    # 减益同样优先抵扣增益血量
    b4 = make_battle()
    z = put(b4, 1, unit_card("x4", R.UNIT_INFANTRY, 2, 2), B.LINE_FRONT, 0)
    steps(b4, 0, [{"op": "buff", "target": ENEMY_ALL, "atk": 0, "hp": 3}])
    steps(b4, 0, [{"op": "debuff", "target": ENEMY_ALL, "atk": 0, "hp": 2}])
    check(z.hp == 3, "减益前置：+0/+3 再 -0/-2 剩 3", z.hp)
    inhibit_enemies(b4)
    check(z.hp == 2, "减益也优先抵扣增益血：抑制后 2/2", (z.atk, z.hp))


# ------------------------------------------------- 2. 数值与词条回卡面
def test_back_to_face():
    print("\n[2] 攻击力 / 行动费 / 上限 / 词条全部回到卡面")
    b = make_battle()
    u = put(b, 1, unit_card("y1", R.UNIT_TANK, 2, 3, op_cost=2,
                            keywords=[R.KW_GUARD]), B.LINE_FRONT, 0)
    steps(b, 0, [{"op": "buff", "target": ENEMY_ALL, "atk": 3, "hp": 0}])
    steps(b, 0, [{"op": "op_cost", "target": ENEMY_ALL, "delta": 2}])
    steps(b, 0, [{"op": "add_keyword", "target": ENEMY_ALL,
                  "keyword": R.KW_ARMOR, "param": 2}])
    check(u.atk == 5 and u.op_cost == 4, "前置：+3 攻、行动费 2→4",
          (u.atk, u.op_cost))
    check(u.has(R.KW_ARMOR) and u.has(R.KW_GUARD), "前置：获得重甲，守护仍在")
    inhibit_enemies(b)
    check(u.atk == 2, "攻击力回卡面 2", u.atk)
    check(u.op_cost == 2, "行动费回卡面 2", u.op_cost)
    check(u.max_hp == 3, "防御上限回卡面 3", u.max_hp)
    check(not u.has(R.KW_ARMOR), "被授予的重甲移除")
    check(not u.has(R.KW_GUARD), "卡面自带的守护也失去（官方：失去所有关键词）")
    check(u.keywords == [], "关键词列表完全清空", u.keywords)

    # 「直到回合结束」的临时词条也一并清掉
    b2 = make_battle()
    v = put(b2, 1, unit_card("y2", R.UNIT_INFANTRY, 1, 1), B.LINE_FRONT, 0)
    steps(b2, 0, [{"op": "add_keyword", "target": ENEMY_ALL,
                   "keyword": R.KW_FURY, "until": "end_of_turn"}])
    check(v.temp_keywords, "前置：拿到临时连击")
    inhibit_enemies(b2)
    check(v.temp_keywords == [] and not v.has(R.KW_FURY),
          "抑制把临时词条一并清掉")


# ------------------------------------------------- 3. 光环停摆
def test_aura_stall():
    print("\n[3] 光环停摆：被抑制者既不发出光环、也不接受光环")
    aura = {"scope": "allies", "atk": 2, "keywords": [R.KW_FURY]}

    # 发出方被抑制 → 友方吃不到光环
    b = make_battle()
    core = put(b, 0, unit_card("c1", R.UNIT_INFANTRY, 2, 3), B.LINE_FRONT, 0)
    friend = put(b, 0, unit_card("c2", R.UNIT_INFANTRY, 2, 3),
                 B.LINE_P0_SUPPORT, 0)
    star = put(b, 0, unit_card("c3", R.UNIT_INFANTRY, 1, 1, aura=aura),
               B.LINE_P0_SUPPORT, 1)
    check(friend.eff_atk == 4 and friend.has(R.KW_FURY),
          "前置：光环生效（友方 2+2 攻，带连击）", friend.eff_atk)
    steps(b, 0, [{"op": "inhibit", "target": "self"}], source=star)
    check(star.inhibited, "光环单位被抑制")
    check(friend.eff_atk == 2 and not friend.has(R.KW_FURY),
          "发出方被抑制 → 友方吃不到光环（攻回 2，连击消失）",
          (friend.eff_atk, friend.has(R.KW_FURY)))
    check(star.eff_atk == 1, "被抑制者自己也不吃任何光环", star.eff_atk)

    # 接受方被抑制 → 光环对它无效
    b2 = make_battle()
    put(b2, 0, unit_card("d1", R.UNIT_INFANTRY, 1, 1, aura=aura),
        B.LINE_P0_SUPPORT, 0)
    target = put(b2, 0, unit_card("d2", R.UNIT_INFANTRY, 2, 3),
                 B.LINE_P0_SUPPORT, 1)
    check(target.eff_atk == 4, "前置：光环 +2 生效", target.eff_atk)
    steps(b2, 0, [{"op": "inhibit", "target": "self"}], source=target)
    check(target.inhibited and target.eff_atk == 2,
          "接受方被抑制 → 光环不再生效（攻回卡面 2）", target.eff_atk)
    check(target.aura_kws == [], "快照里的光环词条为空", target.aura_kws)

    # 未被抑制的其他单位照常吃光环
    check(core.eff_atk == 2, "其余未被抑制的单位不受影响", core.eff_atk)


# ------------------------------------------------- 4. 效果脚本停摆
def test_script_stall():
    print("\n[4] 效果脚本停摆：回合开始 / 亡计都不再触发")
    b = make_battle()
    ts = put(b, 1, unit_card("s1", R.UNIT_INFANTRY, 2, 5,
                             effects=[{"trigger": "turn_start", "steps": [
                                 {"op": "buff", "target": "self",
                                  "atk": 1, "hp": 0}]}]),
             B.LINE_FRONT, 0)
    inhibit_enemies(b)
    check(ts.inhibited, "前置：单位被抑制")
    b.end_turn()          # 玩家0 回合结束 → 玩家1 回合开始
    check(ts.atk == 2, "被抑制单位的「回合开始时 +1 攻」没有触发", ts.atk)

    # 亡计停摆：被抑制的单位被消灭时亡计不触发（对照：正常单位照常触发）
    b2 = make_battle()
    normal = put(b2, 1, unit_card("s2", R.UNIT_INFANTRY, 1, 3,
                                  effects=[{"trigger": "death", "steps": [
                                      {"op": "draw", "n": 1}]}]),
                 B.LINE_FRONT, 0)
    stalled = put(b2, 1, unit_card("s3", R.UNIT_INFANTRY, 1, 3,
                                   effects=[{"trigger": "death", "steps": [
                                       {"op": "draw", "n": 1}]}]),
                  B.LINE_FRONT, 1)
    h1 = len(b2.players[1].hand)
    b2._destroy(normal)
    check(len(b2.players[1].hand) == h1 + 1, "对照：正常单位的亡计抽 1")
    inhibit_enemies(b2)
    h2 = len(b2.players[1].hand)
    b2._destroy(stalled)
    check(len(b2.players[1].hand) == h2, "被抑制单位的亡计停摆（不抽牌）")


# ------------------------------------------------- 5. 抑制 ≠ 压制
def test_inhibit_vs_suppress():
    print("\n[5] 抑制不挡行动；与压制互相独立")
    b = make_battle()
    u = put(b, 0, unit_card("p1", R.UNIT_INFANTRY, 2, 3), B.LINE_FRONT, 0)
    foe = put(b, 1, unit_card("p2", R.UNIT_INFANTRY, 2, 3), B.LINE_FRONT, 1)
    steps(b, 0, [{"op": "inhibit", "target": "self"}], source=u)
    check(u.inhibited and not u.suppressed, "抑制不会顺带压制")
    check(u.can_act_now(), "被抑制的单位仍可行动（抑制只去效果与加成）")
    check(u.to_dict()["can_attack"], "快照里被抑制单位显示可攻击")

    # 被压制的单位被抑制：压制也是单位身上的效果，一并去掉
    steps(b, 0, [{"op": "suppress", "target": ENEMY_ALL}])
    check(foe.suppressed, "前置：敌方单位被压制")
    steps(b, 0, [{"op": "inhibit", "target": ENEMY_ALL}])
    check(foe.inhibited and not foe.suppressed,
          "抑制把压制也一并去掉（压制也是单位身上的效果）")

    # 普通的压制仍在拥有者回合结束时解除（对照组，不受抑制改动影响）
    b2 = make_battle()
    v = put(b2, 1, unit_card("p3", R.UNIT_INFANTRY, 2, 3), B.LINE_FRONT, 0)
    steps(b2, 0, [{"op": "suppress", "target": ENEMY_ALL},
                  {"op": "inhibit", "target": ENEMY_ALL}])
    b2.end_turn()            # 玩家1 回合开始（压制延迟到玩家1回合结束才解除）
    b2.end_turn()            # 玩家1 回合结束 → 压制解除，切回玩家0
    check(not v.suppressed, "压制已在拥有者回合结束时解除")
    check(v.inhibited, "抑制不随回合结束解除（持续到单位离场）")


# ------------------------------------------------- 6. 跨回合持续 + 总部免疫
def test_persist_and_hq():
    print("\n[6] 抑制跨回合持续；无法作用于总部")
    b = make_battle()
    u = put(b, 0, unit_card("q1", R.UNIT_INFANTRY, 2, 3, keywords=[R.KW_GUARD]),
            B.LINE_FRONT, 0)
    steps(b, 0, [{"op": "inhibit", "target": "self"}], source=u)
    b.end_turn()
    b.end_turn()
    check(u.inhibited, "过了两个回合抑制仍在")
    check(u.atk == 2 and u.op_cost == 1, "数值保持在卡面（不再吃任何加成）",
          (u.atk, u.op_cost))

    # 总部不吃抑制
    b2 = make_battle()
    hq0 = b2.players[0].hq
    hq_hp = hq0.hp
    steps(b2, 1, [{"op": "inhibit", "target": {"of": "enemies", "pick": "all"}}])
    check(not getattr(hq0, "inhibited", False), "总部不会被抑制")
    check(hq0.hp == hq_hp, "总部防御力不受抑制影响", (hq0.hp, hq_hp))


# ------------------------------------------------- 7. 引擎文案与术语表
def test_return_hand_clears():
    print("\n[7] 返回手牌后失去抑制状态（官方口径）")
    b = make_battle()
    u = put(b, 0, unit_card("rh1", R.UNIT_INFANTRY, 2, 2,
                            keywords=[R.KW_GUARD, R.KW_BLITZ]),
            B.LINE_FRONT, 0)
    steps(b, 0, [{"op": "inhibit", "target": "self"}], source=u)
    check(u.inhibited and not u.has(R.KW_GUARD), "前置：被抑制，失去守护")
    # 被抑制的单位可以照常返回手牌（AH10 一类弹回）
    steps(b, 0, [{"op": "return_hand", "target": "self"}], source=u)
    check(not u.alive, "单位离场返回手牌")
    check(any(c["id"] == "rh1" for c in b.players[0].hand),
          "卡回到手牌", [c["id"] for c in b.players[0].hand])
    # 重新部署：新单位失去抑制状态，卡面词条与能力恢复
    i = next(k for k, c in enumerate(b.players[0].hand) if c["id"] == "rh1")
    b.players[0].kredits = 12
    ok = b.deploy(0, i)
    check(ok[0], "重新部署成功", ok[1] if isinstance(ok, tuple) else ok)
    nu = [x for x in b.units_of(0) if x.card.get("id") == "rh1"][0]
    check(not nu.inhibited, "重新部署后失去抑制状态")
    check(nu.has(R.KW_GUARD) and nu.has(R.KW_BLITZ),
          "卡面词条随重新部署恢复")


def test_text_and_terms():
    print("\n[8] 卡面文案 / 术语表 / 快照字段")
    text = E.describe_effects([{"trigger": "deploy", "steps": [
        {"op": "inhibit", "target": {"of": "enemies", "pick": "all"}}]}])
    check("抑制" in text and "已损失的血量不回复" in text,
          "效果文案含「抑制」与血量说明", text)
    check(R.INHIBIT_TERM.get("name") == "抑制" if hasattr(R, "INHIBIT_TERM")
          and isinstance(R.INHIBIT_TERM, dict) else True,
          "术语表登记（如有）")
    b = make_battle()
    u = put(b, 0, unit_card("r1", R.UNIT_INFANTRY, 2, 3), B.LINE_FRONT, 0)
    d = u.to_dict()
    check("inhibited" in d, "快照输出 inhibited 字段")
    steps(b, 0, [{"op": "inhibit", "target": "self"}], source=u)
    check(u.to_dict()["inhibited"] is True, "抑制后快照 inhibited=True")


# ------------------------------------------------- 主流程
if __name__ == "__main__":
    test_hp_examples()
    test_back_to_face()
    test_aura_stall()
    test_script_stall()
    test_inhibit_vs_suppress()
    test_persist_and_hq()
    test_return_hand_clears()
    test_text_and_terms()
    print(f"\n===== 抑制机制测试：通过 {PASS} / 失败 {FAIL} =====")
    sys.exit(1 if FAIL else 0)
