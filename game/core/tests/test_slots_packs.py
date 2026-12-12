# -*- coding: utf-8 -*-
"""2039 v2 —— 指挥点槽扩张/破坏（俗称跳费/炸槽）/ 卡包概率 / 重复规则 / 分类总表 测试"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from game.core import rules as R          # noqa: E402
from game.core import deck as D           # noqa: E402
from game.core import battle as B         # noqa: E402
from game.core import effects as E        # noqa: E402
from game.core import progression as PG   # noqa: E402
from game.core import cardclass as CC     # noqa: E402

POOL = D.load_pool()

N_OK = N_BAD = 0


def check(cond, msg):
    global N_OK, N_BAD
    if cond:
        N_OK += 1
        print(f"  ✓ {msg}")
    else:
        N_BAD += 1
        print(f"  ✗ {msg}")


def unit_card(ut=R.UNIT_INFANTRY, atk=3, hp=5, effects=None, cost=2, op_cost=1):
    return {"id": f"t_{ut}_{atk}_{hp}", "name": f"T-{ut}", "country": "baqian",
            "country_name": "白迁", "tier": R.TIER_MAIN, "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_UNIT, "unit_type": ut,
            "unit_type_name": R.unit_type_name(ut), "cost": cost, "op_cost": op_cost,
            "atk": atk, "hp": hp, "keywords": [], "params": {}, "text": "",
            "order_effect": None, "cm_trigger": None, "effects": effects or []}


def order_card(key, param=1, cost=1):
    return {"id": f"t_order_{key}", "name": f"指令-{key}", "country": "baqian",
            "country_name": "白迁", "tier": R.TIER_MAIN, "weight": 1.0,
            "rarity": "standard", "kind": R.KIND_ORDER, "unit_type": None,
            "unit_type_name": "指令", "cost": cost, "op_cost": 0, "atk": 0, "hp": 0,
            "keywords": [], "params": {}, "text": "",
            "order_effect": {"key": key, "target": "none", "param": param},
            "cm_trigger": None, "effects": []}


def mk_battle(seed=1):
    d0 = {"hq": "hq_baqian", "main": "baqian", "cards": ["t_inf"] * 8}
    d1 = {"hq": "hq_moguo", "main": "moguo", "cards": ["t_inf"] * 8}
    pool = {"t_inf": unit_card(), "hq_baqian": _hq("hq_baqian", "baqian"),
            "hq_moguo": _hq("hq_moguo", "moguo")}
    b = B.Battle(d0, d1, pool, seed=seed, first=0)
    b.start_game()
    return b, pool


def _hq(cid, nation):
    return {"id": cid, "name": "总部", "country": nation, "country_name": nation,
            "tier": R.TIER_MAIN, "weight": 0.0, "rarity": "standard",
            "kind": R.KIND_HQ, "unit_type": None, "unit_type_name": "总部",
            "cost": 0, "op_cost": 0, "atk": 0, "hp": R.HQ_DEFENSE, "keywords": [],
            "params": {}, "text": "", "order_effect": None, "cm_trigger": None,
            "effects": []}


# ================================================================= 跳费
def test_gain_slot_order():
    """指令·跳费：永久 +1 槽，且下回合槽位不回退"""
    b, pool = mk_battle()
    p = b.players[0]
    p.kredit_max, p.kredits = 3, 3
    card = order_card("gain_slot", 1, 2)
    p.hand.append(card)
    before_max, before_k = p.kredit_max, p.kredits
    ok, msg = b.deploy(0, len(p.hand) - 1)
    check(ok, f"跳费指令可打出（{msg}）")
    check(p.kredit_max == before_max + 1, f"槽位 {before_max} → {p.kredit_max}")
    check(p.kredits == before_k - 2 + 1, f"指挥点 {before_k} → {p.kredits}（付2补1）")
    # 结束回合 → 对手回合 → 再回到我方，槽位应为 5
    b.end_turn(); b.end_turn()
    check(b.players[0].kredit_max == before_max + 2,
          f"两回合后槽位 {b.players[0].kredit_max}（跳费永久生效）")


def test_gain_slot_effect_script():
    """单位脚本·跳费：部署时获得 1 个指挥点槽"""
    eff = [{"trigger": "deploy", "steps": [{"op": "gain_slot", "n": 1, "side": "self"}]}]
    card = unit_card(R.UNIT_ARTILLERY, 3, 4, effects=eff, cost=2)
    d0 = {"hq": "hq_baqian", "main": "baqian", "cards": ["c"] * 8}
    d1 = {"hq": "hq_moguo", "main": "moguo", "cards": ["t_inf"] * 8}
    pool = {"c": card, "t_inf": unit_card(), "hq_baqian": _hq("hq_baqian", "baqian"),
            "hq_moguo": _hq("hq_moguo", "moguo")}
    b = B.Battle(d0, d1, pool, seed=2, first=0)
    b.start_game()
    p = b.players[0]
    p.kredit_max, p.kredits = 4, 4
    p.hand = [dict(card)]
    before = p.kredit_max
    ok, _ = b.deploy(0, 0)
    check(ok and p.kredit_max == before + 1, f"部署脚本跳费：槽位 {before} → {p.kredit_max}")
    check(any("指挥点上限永久 +" in l["text"] for l in b.log), "日志写明「指挥点上限永久 +N」")


def test_gain_slot_cap():
    """跳费上限：不能超过 12 槽"""
    b, _ = mk_battle()
    p = b.players[0]
    p.kredit_max, p.kredits = R.SLOT_CAP, R.SLOT_CAP
    got = p.gain_slot(1)
    check(got == 0 and p.kredit_max == R.SLOT_CAP, f"满槽跳费无效（槽位 {p.kredit_max}）")


# ================================================================= 炸槽
def test_destroy_slot_order():
    """指令·炸槽：敌方槽位 -1，当前指挥点同步削减"""
    b, pool = mk_battle()
    me, foe = b.players[0], b.players[1]
    foe.kredit_max, foe.kredits = 4, 4
    card = order_card("destroy_slot", 1, 2)
    me.hand.append(card)
    me.kredits = 5
    ok, msg = b.deploy(0, len(me.hand) - 1)
    check(ok, f"炸槽指令可打出（{msg}）")
    check(foe.kredit_max == 3, f"敌方槽位 4 → {foe.kredit_max}")
    check(foe.kredits == 3, f"敌方当前指挥点同步 → {foe.kredits}")


def test_destroy_slot_effect_script():
    """单位脚本·炸槽"""
    eff = [{"trigger": "deploy", "steps": [{"op": "destroy_slot", "n": 1, "side": "enemy"}]}]
    card = unit_card(R.UNIT_FIGHTER, 3, 4, effects=eff, cost=2)
    d0 = {"hq": "hq_baqian", "main": "baqian", "cards": ["c"] * 8}
    d1 = {"hq": "hq_moguo", "main": "moguo", "cards": ["t_inf"] * 8}
    pool = {"c": card, "t_inf": unit_card(), "hq_baqian": _hq("hq_baqian", "baqian"),
            "hq_moguo": _hq("hq_moguo", "moguo")}
    b = B.Battle(d0, d1, pool, seed=3, first=0)
    b.start_game()
    b.players[0].kredits = 5
    b.players[1].kredit_max = 4
    b.players[1].kredits = 4
    b.players[0].hand = [dict(card)]
    ok, _ = b.deploy(0, 0)
    check(ok and b.players[1].kredit_max == 3,
          f"部署脚本炸槽：敌方槽位 4 → {b.players[1].kredit_max}")
    check(any("指挥点上限永久 -" in l["text"] for l in b.log), "日志写明「指挥点上限永久 -N」")


def test_destroy_slot_floor():
    """炸槽下限：敌方 0 槽时不再下降"""
    b, _ = mk_battle()
    p = b.players[1]
    p.kredit_max, p.kredits = 0, 0
    lost = p.destroy_slot(2)
    check(lost == 0 and p.kredit_max == 0, "0 槽时炸槽无效且不出现负数")


def test_slot_text_description():
    """卡面文本能正确渲染跳费 / 炸槽"""
    t1 = E.describe_step({"op": "gain_slot", "n": 1, "side": "self"})
    t2 = E.describe_step({"op": "destroy_slot", "n": 2, "side": "enemy"})
    check("指挥点上限永久 +" in t1, f"扩张槽描述：{t1}")
    check("指挥点上限永久 -" in t2 and "2" in t2, f"破坏槽描述：{t2}")


# ================================================================= 卡包概率
def test_pack_elite_rate():
    """精英每张约 3%"""
    for w in R.WEIGHTS:
        s = PG.simulate_packs(POOL, w, n=20000, seed=w * 10)
        e = s["per_card"]["elite"]
        check(2.6 <= e <= 3.6, f"权重{w:.1f} 精英每张 {e}%（目标 3%）")


def test_pack_always_has_limited_plus():
    """每包必有至少 1 张优秀及以上"""
    for w in R.WEIGHTS:
        s = PG.simulate_packs(POOL, w, n=8000, seed=int(w * 100))
        check(s["pack_without_pity_pct"] == 0.0,
              f"权重{w:.1f} 无优秀+的包占比 {s['pack_without_pity_pct']}%（应为 0）")


def test_pack_size_and_price():
    pf = PG.Profile(currency=10000)
    pf.add_rp("baqian", R.RESEARCH_THRESHOLDS[5.0])
    r = PG.open_pack(pf, POOL, 3.0)
    check(r["ok"] and len(r["cards"]) == 5, f"一包 {len(r['cards'])} 张")
    check(pf.currency == 10000 - R.PACK_PRICE, f"扣费正确（余 {pf.currency}）")


def test_open_pack_real():
    pf = PG.Profile(currency=100000)
    pf.add_rp("baqian", R.RESEARCH_THRESHOLDS[5.0])
    got_limited_plus = 0
    for i in range(200):
        r = PG.open_pack(pf, POOL, 2.0, seed=i)
        if any(x["card"]["rarity"] in PG.PITY_RARITIES for x in r["cards"]):
            got_limited_plus += 1
    check(got_limited_plus == 200, f"200 包全部含优秀+（{got_limited_plus}/200）")


# ================================================================= 重复规则
def test_duplicate_until_cap():
    """未满上限前可重复获得，达到上限后不再进入候选池"""
    std = next(c for c in POOL.values()
               if c["kind"] == R.KIND_UNIT and c["rarity"] == "standard")
    cap = R.max_copies("standard")
    pf = PG.Profile()
    for i in range(cap):
        res = pf.add_card(std["id"], POOL)
        check(not res["dup"] and pf.copies(std["id"]) == i + 1,
              f"第 {i + 1} 次获得「{std['name'][:14]}」→ 持有 {pf.copies(std['id'])}")
    res = pf.add_card(std["id"], POOL)
    check(res["dup"] and res["scrap"] > 0, f"第 {cap + 1} 次 → 自动分解 +{res['scrap']}")
    b = PG._pool_for(std["weight"], std["country"], POOL, pf)
    check(all(c["id"] != std["id"] for c in b["standard"]),
          "满 4 张后该卡已从候选池移除")


def test_elite_cap_is_one():
    elite = next(c for c in POOL.values() if c["rarity"] == "elite")
    pf = PG.Profile()
    pf.add_card(elite["id"], POOL)
    res = pf.add_card(elite["id"], POOL)
    check(res["dup"] and pf.copies(elite["id"]) == 1, "精英满 1 张后重复即分解")


def test_same_pack_can_duplicate():
    """同一包内允许出现重复（普通卡未满上限时）"""
    pf = PG.Profile(currency=100000)
    pf.add_rp("baqian", R.RESEARCH_THRESHOLDS[5.0])
    found = False
    for i in range(300):
        r = PG.open_pack(pf, POOL, 1.0, seed=1000 + i)
        ids = [x["card"]["id"] for x in r["cards"]]
        if len(ids) != len(set(ids)):
            found = True
            break
    check(found, "300 包内出现过「同一包含重复卡」的情况（符合预期）")


# ================================================================= 分类总表
def test_class_table_complete():
    for ut in R.UNIT_TYPE_LIST:
        cl = CC.UNIT_CLASS[ut]
        for rk in R.RARITY_ORDER:
            assert rk in cl["rarity_bonus"], f"{ut}/{rk} 缺少稀有度预算"
    for rk in R.RARITY_ORDER:
        assert rk in CC.KEYWORD_POOL and CC.KEYWORD_POOL[rk]
        assert rk in CC.EFFECT_POOL and CC.EFFECT_POOL[rk]
        for k in CC.EFFECT_POOL[rk]:
            assert k in CC.EFFECT_BUILDERS, f"效果 {k} 没有构造器"
    check(True, "单位数值表 6 类型 × 4 稀有度完整；关键词/效果公共池 4 档齐全且均有构造器")


def test_no_type_tendency():
    """单位类型不再决定关键词与效果：分类表里不应再有 keywords/effects 字段"""
    for ut in R.UNIT_TYPE_LIST:
        assert "keywords" not in CC.UNIT_CLASS[ut], f"{ut} 仍有关键词倾向"
        assert "effects" not in CC.UNIT_CLASS[ut], f"{ut} 仍有效果倾向"
    # 各稀有度的关键词池应当与单位类型无关（同一个池供全部类型使用）
    for rk in R.RARITY_ORDER:
        assert len(set(CC.KEYWORD_POOL[rk])) >= 5
    check(True, "单位类型不再倾向关键词/效果（只决定数值）")


def test_class_table_has_slot_effects():
    has_ramp = any("gain_slot" in k for r in R.RARITY_ORDER for k in CC.EFFECT_POOL[r])
    has_break = any("destroy_slot" in k for r in R.RARITY_ORDER for k in CC.EFFECT_POOL[r])
    check(has_ramp, "分类表中存在指挥点槽扩张效果")
    check(has_break, "分类表中存在指挥点槽破坏效果")
    check("gain_slot" in CC.ORDER_CLASS and "destroy_slot" in CC.ORDER_CLASS,
          "指令分类表含 跳费/炸槽 两类")


def test_pool_follows_class_table():
    """卡池里确实按分类表生成了跳费 / 炸槽 卡"""
    ramp = [c for c in POOL.values()
            if (c.get("order_effect") or {}).get("key") == "gain_slot"]
    brk = [c for c in POOL.values()
           if (c.get("order_effect") or {}).get("key") == "destroy_slot"]
    unit_slot = [c for c in POOL.values()
                 if any(s.get("op") in ("gain_slot", "destroy_slot")
                        for e in (c.get("effects") or []) for s in e["steps"])]
    check(len(ramp) > 0, f"卡池含扩张指挥点槽指令 {len(ramp)} 张")
    check(len(brk) > 0, f"卡池含破坏敌方指挥点槽指令 {len(brk)} 张")
    check(len(unit_slot) > 0, f"卡池含指挥点槽相关单位 {len(unit_slot)} 张")


def test_report_renders():
    md = CC.report_markdown(list(POOL.values()))
    check("卡牌分类总表" in md and len(md) > 2000, f"分类总表渲染成功（{len(md)} 字符）")


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for n, f in fns:
        try:
            f()
        except AssertionError as e:
            N_BAD += 1
            print(f"  ✗ {n}: {e}")
        except Exception as e:                        # noqa: BLE001
            N_BAD += 1
            print(f"  ✗ {n}: {type(e).__name__}: {e}")
    print(f"\n{N_OK}/{N_OK + N_BAD} 通过")
    sys.exit(1 if N_BAD else 0)
