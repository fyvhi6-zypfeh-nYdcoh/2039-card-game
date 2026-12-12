# -*- coding: utf-8 -*-
"""2039 v2 核心冒烟测试（pytest 或 python 直接运行）"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from game.core import rules as R          # noqa: E402
from game.core import countries as C      # noqa: E402
from game.core import deck as D           # noqa: E402
from game.core import battle as B         # noqa: E402
from game.core import ai as A             # noqa: E402
from game.core import progression as PG   # noqa: E402

POOL = D.load_pool()


def mkcard(unit_type=R.UNIT_INFANTRY, atk=3, hp=5, keywords=(), cost=2, op_cost=1,
           name="测试卡", tier=R.TIER_MAIN, country="baqian", rarity="standard"):
    """构造一张可控的合成单位卡（避免测试依赖卡池随机抽样）"""
    return {
        "id": f"synth_{name}_{unit_type}", "name": name, "country": country,
        "country_name": "测试", "tier": tier, "weight": 1.0, "rarity": rarity,
        "kind": R.KIND_UNIT, "unit_type": unit_type,
        "unit_type_name": R.unit_type_name(unit_type),
        "cost": cost, "op_cost": op_cost, "atk": atk, "hp": hp,
        "keywords": list(keywords), "params": {}, "text": "",
        "order_effect": None, "cm_trigger": None, "effects": [],
    }


# ---------------------------------------------------------------- 国家配额
# 已下线的国家（真实世界大国 + 全部副国），不允许再出现在任何国家表中
REMOVED_NATIONS = {
    "wuheiren": "无黑人民共和国", "zhonghua": "中华联邦", "meilijian": "美利坚合众国",
    "oulian": "欧洲联合共和国", "riben": "日本国", "buliedian": "大不列颠联邦",
    "falanxi": "法兰西共同体", "xibanya": "西班牙共和国", "tuerqi": "土耳其共和国",
    "agenting": "阿根廷共和国", "aodaliya": "澳大利亚联邦", "bosi": "波斯共和国",
    "fenlan": "芬兰共和国",
    "shihama": "是哈马国", "yindu": "印度共和国", "jiada": "加大共和国",
    "modongge": "墨东哥共和国", "baxi": "巴西共和国", "beimoguo": "北末国",
    "nanfei": "南非联邦", "kuanghua": "矿华人民共和国", "daihelan": "戴荷兰国",
    "katahena": "卡塔赫纳共和国",
}


def test_nation_tiers():
    assert len(C.nations_of(R.TIER_MAIN)) == 6
    assert len(C.nations_of(R.TIER_ALLY)) == 8
    assert len(C.nations_of(R.TIER_MINOR)) == 0, "副国应已整体移除"
    for code, name in REMOVED_NATIONS.items():
        assert all(n["code"] != code for n in C.ALL_NATIONS), f"{name} 应已移除"
        assert all(name not in n["name"] for n in C.ALL_NATIONS), f"{name} 应已移除"
    # 葡萄牙已升为盟国，且补全盟国卡池（25 张）
    pt = C.NATION_BY_CODE["putaoya"]
    assert pt["tier"] == R.TIER_ALLY
    assert C.nation_card_count(R.TIER_ALLY) == 25
    # 风格改写
    style = {n["code"]: n["style"] for n in C.ALL_NATIONS}
    assert style["moguo"] == "远洋炮击与装甲突击"
    assert style["dalei"] == "战略轰炸与正面推进"
    assert style["baqian"] == "大战略步兵与空中优势"


def test_rarity_quota():
    assert C.nation_rarity_count(R.TIER_MAIN) == {"elite": 5, "special": 10, "limited": 15, "standard": 20}
    assert C.nation_rarity_count(R.TIER_ALLY) == {"elite": 0, "special": 5, "limited": 8, "standard": 12}
    assert C.nation_rarity_count(R.TIER_MINOR) == {"elite": 0, "special": 0, "limited": 0, "standard": 0}


def test_per_weight_quota():
    for w in R.WEIGHTS:
        assert sum(C.quota(R.TIER_MAIN, w).values()) == 10
        assert sum(C.quota(R.TIER_ALLY, w).values()) == 5
        assert sum(C.quota(R.TIER_MINOR, w).values()) == 0


def test_copy_limits():
    assert [R.max_copies(k) for k in ("elite", "special", "limited", "standard")] == [1, 2, 3, 4]


# ---------------------------------------------------------------- 卡池
def test_pool_size():
    expected = (len(C.nations_of(R.TIER_MAIN)) * C.nation_card_count(R.TIER_MAIN)
                + len(C.nations_of(R.TIER_ALLY)) * C.nation_card_count(R.TIER_ALLY)
                + len(C.nations_of(R.TIER_MAIN)))          # 每个主国 1 张总部
    assert len(POOL) == expected, f"{len(POOL)} != {expected}"


def test_all_nations_have_quota_cards():
    for n in C.ALL_NATIONS:
        ids = [c for c in POOL.values() if c["country"] == n["code"] and c["kind"] != R.KIND_HQ]
        assert len(ids) == C.nation_card_count(n["tier"]), n["name"]


def test_unit_types_exist():
    kinds = {c["unit_type"] for c in POOL.values() if c["kind"] == R.KIND_UNIT}
    assert set(R.UNIT_TYPE_LIST).issubset(kinds)


# ---------------------------------------------------------------- 卡组
def test_auto_deck_legal():
    for i in range(5):
        d = D.auto_build("baqian", POOL, ["deyizhi"], seed=i)
        v = D.validate(d, POOL)
        assert v["ok"], v["errors"]
        assert v["stats"]["main_cards"] >= R.DECK_MAIN_MIN
        assert v["stats"]["ally_cards"] <= R.DECK_ALLY_MAX
        assert v["stats"]["minor_cards"] == 0


def test_deck_rejects_over_copies():
    elite = next(c for c in POOL.values()
                 if c["country"] == "baqian" and c["rarity"] == "elite" and c["kind"] != R.KIND_HQ)
    d = D.auto_build("baqian", POOL, seed=3)  # noqa
    d["cards"] = d["cards"][:38] + [elite["id"]] * 2
    v = D.validate(d, POOL)
    assert not v["ok"] and any("同名最多 1 张" in e for e in v["errors"])
    assert v["hard"], "超限要进硬性违规列表（保存/开局都会拦）"


def test_deck_rejects_too_many_nations():
    d = D.auto_build("baqian", POOL, seed=4)
    ally = [c for c in POOL.values() if c["tier"] == R.TIER_ALLY and c["kind"] == R.KIND_UNIT]
    by_code = {}
    for c in ally:
        by_code.setdefault(c["country"], []).append(c["id"])
    codes = list(by_code)[:3]
    # 轮流取，确保三个国家都进卡组
    ids, i = [], 0
    while len(ids) < 15:
        for cd in codes:
            if i < len(by_code[cd]) and len(ids) < 15:
                ids.append(by_code[cd][i])
        i += 1
    d["cards"] = d["cards"][:25] + ids
    v = D.validate(d, POOL)
    assert not v["ok"] and any("最多只能带 2 个国家" in e for e in v["errors"])


# ---------------------------------------------------------------- 战斗
def _mk(seed=1, m0="baqian", m1="moguo"):
    d0 = D.auto_build(m0, POOL, ["deyizhi"], seed=seed * 2 + 1)
    d1 = D.auto_build(m1, POOL, ["aiji"], seed=seed * 2 + 2)
    return B.Battle(d0, d1, POOL, seed=seed, first=seed % 2)


def test_battle_runs_to_end():
    b = _mk(7)
    b.start_game()
    t = 0
    while b.winner is None and t < 150:
        A.ai_take_turn(b, b.current)
        b.end_turn()
        t += 1
    assert b.winner in (0, 1)
    assert b.players[b.winner].hq.hp > 0
    assert b.players[1 - b.winner].hq.hp <= 0


def test_hq_placement_and_line_rules():
    b = _mk(11)
    b.start_game()
    assert b.players[0].hq.line == 0 and b.players[0].hq.slot == 2
    assert b.players[1].hq.line == 2 and b.players[1].hq.slot == 2
    assert b.frontline_controller() is None


def test_helicopter_takes_no_counter_but_deals_counter():
    """直升机：攻击不受反击；被攻击时仍造成反击伤害"""
    b = _mk(3)
    b.start_game()
    heli_card = mkcard(R.UNIT_HELICOPTER, 4, 6, name="武直")
    h = B.Unit(heli_card, 0)
    b._place(h, 0, 0)
    h.refresh_turn()
    h.just_deployed = False
    tgt_card = mkcard(R.UNIT_INFANTRY, 3, 6, name="步兵")
    t = B.Unit(tgt_card, 1)
    b._place(t, 1, 0)
    hp_before = h.hp
    b._combat(h, t)
    assert h.hp == hp_before, "直升机攻击时不应受到反击伤害"
    # 反过来：步兵攻击直升机，应吃到反击
    inf = B.Unit(tgt_card, 1)
    b._place(inf, 1, 1)
    inf.refresh_turn()
    h2 = B.Unit(heli_card, 0)
    b._place(h2, 0, 1)
    before = inf.hp
    b._combat(inf, h2)
    assert inf.hp < before, "直升机被攻击时应造成反击伤害"


def test_artillery_ignores_no_counter():
    b = _mk(5)
    b.start_game()
    art = next(c for c in POOL.values() if c["unit_type"] == R.UNIT_ARTILLERY)
    a = B.Unit(art, 0)
    b._place(a, 0, 0)
    a.refresh_turn(); a.just_deployed = False
    inf = next(c for c in POOL.values() if c["unit_type"] == R.UNIT_INFANTRY)
    t = B.Unit(inf, 1)
    b._place(t, 2, 0)
    hp0 = a.hp
    b._combat(a, t)
    assert a.hp == hp0


def test_bomber_blocked_by_fighter():
    b = _mk(6)
    b.start_game()
    bomber = next(c for c in POOL.values() if c["unit_type"] == R.UNIT_BOMBER)
    fighter = next(c for c in POOL.values() if c["unit_type"] == R.UNIT_FIGHTER)
    bm = B.Unit(bomber, 0); b._place(bm, 0, 0)
    bm.refresh_turn(); bm.just_deployed = False
    ft = B.Unit(fighter, 1); b._place(ft, 2, 0)
    inf = next(c for c in POOL.values() if c["unit_type"] == R.UNIT_INFANTRY)
    t = B.Unit(inf, 1); b._place(t, 2, 1)
    names = [x["uid"] for x in b.legal_targets(0, bm.uid)]
    assert t.uid not in names, "目标阵线有敌方战斗机时，轰炸机不能攻击其他目标"


def test_guard_blocks_non_artillery():
    b = _mk(8)
    b.start_game()
    guard_card = mkcard(R.UNIT_INFANTRY, 2, 6, [R.KW_GUARD], name="守卫")
    g = B.Unit(guard_card, 1); b._place(g, 2, 2)
    victim_card = mkcard(R.UNIT_INFANTRY, 2, 4, name="受护者")
    v = B.Unit(victim_card, 1); b._place(v, 2, 3)
    assert b._is_guarded(v) is True
    a = B.Unit(mkcard(R.UNIT_INFANTRY, 3, 5, name="攻击方"), 0); b._place(a, 1, 0)
    a.refresh_turn(); a.just_deployed = False
    assert all(t["uid"] != v.uid for t in b.legal_targets(0, a.uid))


# ---------------------------------------------------------------- 进度
def test_research_unlock():
    pf = PG.Profile()
    assert pf.unlocked_weight("baqian") == 1.0
    pf.add_rp("baqian", R.RESEARCH_THRESHOLDS[3.0])
    assert pf.unlocked_weight("baqian") == 3.0
    nxt = pf.next_unlock("baqian")
    assert nxt["weight"] == 4.0


def test_pack_and_disenchant():
    pf = PG.Profile(currency=10000)
    pf.add_rp("baqian", R.RESEARCH_THRESHOLDS[5.0])
    r = PG.open_pack(pf, POOL, 3.0)
    assert r["ok"] and len(r["cards"]) == R.PACK_SIZE
    assert pf.currency == 10000 - R.PACK_PRICE
    # 重复副本自动分解
    cid = list(pf.collection)[0]
    card = POOL[cid]
    for _ in range(R.max_copies(card["rarity"]) + 2):
        res = pf.add_card(cid, POOL)
    assert res["dup"] is True and pf.scrap > 0


def test_pack_locked_by_weight():
    pf = PG.Profile(currency=10000)
    r = PG.open_pack(pf, POOL, 4.0)
    assert not r["ok"] and "尚未解锁" in r["msg"]


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    bad = 0
    for n, f in fns:
        try:
            f()
            print(f"  ✓ {n}")
        except AssertionError as e:
            bad += 1
            print(f"  ✗ {n}: {e}")
        except Exception as e:                        # noqa: BLE001
            bad += 1
            print(f"  ✗ {n}: {type(e).__name__}: {e}")
    print(f"\n{len(fns) - bad}/{len(fns)} 通过")
    sys.exit(1 if bad else 0)
