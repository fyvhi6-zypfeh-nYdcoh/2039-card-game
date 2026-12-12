# -*- coding: utf-8 -*-
"""game/core/tests/test_vanilla.py —— 白板单位（KARDS 基准）测试"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))))

from game.core import vanilla as V
from game.core import rules as R
from game.core import deck as D
from game.core import countries as C

PASS, FAIL = [], []


def check(ok: bool, label: str):
    (PASS if ok else FAIL).append(label)
    print(("✓ " if ok else "✗ ") + label)


POOL = D.load_pool()


# ------------------------------------------------------------------ 基准线
def test_hand_table():
    """白板数值 = 手感表逐格敲定（不再是「费用×2+1」公式）"""
    for ut in R.UNIT_TYPE_LIST:
        bad = [c for c in range(1, 11)
               if V.vanilla_stats(ut, c)[:2] != V.STAT_TABLE[ut][c]]
        check(not bad, f"{R.unit_type_name(ut)} 1~10 费全部命中手感表"
                       + (f"（异常 {bad}）" if bad else ""))


def test_infantry_anchors():
    """锚点：KARDS 实测卡（部署费/行动费/攻/防）"""
    anchors = [
        (R.UNIT_INFANTRY, 3, (3, 6)),   # 3/1/3/6 第 980 国民掷弹兵团，公认标准白板
        (R.UNIT_INFANTRY, 4, (6, 7)),   # 4/1/6/7 由「466 烟幕」（第 104 步兵团 6/6）反推
        (R.UNIT_INFANTRY, 1, (1, 2)),   # 1/0/1/2 德国第一步兵团
        (R.UNIT_FIGHTER, 1, (1, 3)),    # 1 费 1/3 格斗士
        (R.UNIT_BOMBER, 3, (2, 2)),     # 3 费 2/2
    ]
    for ut, c, want in anchors:
        a, h, o = V.vanilla_stats(ut, c)
        check((a, h) == want, f"{R.unit_type_name(ut)} {c} 费 = {a}/{h}（锚点 {want[0]}/{want[1]}）")
    # 1 费步兵的备选身材 2/2（KARDS 1/1/2/2）
    check(V.ALT_TABLE[R.UNIT_INFANTRY][1] == (2, 2), "1 费步兵备选身材 2/2 在表内")


def test_fighter_equals_cost():
    """KARDS：无词条战斗机 攻 ≈ 防 ≈ 费用"""
    for c in (3, 4, 5, 6):
        a, h, _ = V.vanilla_stats(R.UNIT_FIGHTER, c)
        check(a == c and h == c, f"战斗机 {c} 费 = {a}/{h}（攻=防=费用）")
    a, h, _ = V.vanilla_stats(R.UNIT_FIGHTER, 1)
    check((a, h) == (1, 3), f"战斗机 1 费特例 = {a}/{h}（KARDS 格斗士 1/3）")
    a, h, _ = V.vanilla_stats(R.UNIT_FIGHTER, 2)
    check((a, h) == (2, 2), f"战斗机 2 费特例 = {a}/{h}（KARDS 野猫 2/2）")


def test_bomber_baseline():
    """KARDS：轰炸机 3 费 2/2"""
    a, h, _ = V.vanilla_stats(R.UNIT_BOMBER, 3)
    check((a, h) == (2, 2), f"轰炸机 3 费 = {a}/{h}（KARDS 2/2）")


def test_infantry_defensive():
    """步兵贴基准线且偏防御"""
    for c in (3, 4, 5, 6):
        a, h, _ = V.vanilla_stats(R.UNIT_INFANTRY, c)
        check(h >= a, f"步兵 {c} 费 {a}/{h} 偏防御")


def test_type_ordering():
    """同费用下身材：步兵 > 坦克 > 火炮 / 轰炸机"""
    for c in (3, 4, 5):
        inf = sum(V.vanilla_stats(R.UNIT_INFANTRY, c)[:2])
        tnk = sum(V.vanilla_stats(R.UNIT_TANK, c)[:2])
        art = sum(V.vanilla_stats(R.UNIT_ARTILLERY, c)[:2])
        bom = sum(V.vanilla_stats(R.UNIT_BOMBER, c)[:2])
        check(inf >= tnk >= art, f"{c} 费 步兵{inf} ≥ 坦克{tnk} ≥ 火炮{art}")
        check(art >= bom, f"{c} 费 火炮{art} ≥ 轰炸机{bom}")


def test_op_cost():
    """行动花费符合 KARDS 实测"""
    want = {1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 6: 2, 7: 2, 8: 2, 9: 3, 10: 2}
    ok = all(V.vanilla_stats(R.UNIT_INFANTRY, c)[2] == want[c] for c in want)
    check(ok, "行动花费表与 KARDS 实测一致（1~4→1，5~8→2，9→3，10→2）")


# ------------------------------------------------------------------ 卡池中的白板
def test_pool_has_vanilla():
    van = [c for c in POOL.values() if c.get("vanilla")]
    std_unit = [c for c in POOL.values()
                if c["rarity"] == "standard" and c["kind"] == R.KIND_UNIT]
    # 白板封顶 4 费后总量下降（原 141 张里有 56 张是 5 费以上），
    # 改看「普通单位里的白板占比」——铁卡骨架仍以白板为主
    ratio = len(van) / max(1, len(std_unit))
    check(ratio >= 0.45, f"白板 {len(van)} 张，占普通单位 {len(std_unit)} 的 {ratio:.0%}（≥45%）")
    check(all(c["rarity"] == "standard" for c in van), "白板只出现在普通稀有度")
    check(all(c["kind"] == R.KIND_UNIT for c in van), "白板都是单位卡")


def test_vanilla_is_blank():
    """白板 = 无关键词、无效果脚本"""
    van = [c for c in POOL.values() if c.get("vanilla")]
    check(all(not c.get("keywords") for c in van), "白板无任何关键词")
    check(all(not c.get("effects") for c in van), "白板无任何效果脚本")
    check(all(not c.get("params") for c in van), "白板无关键词参数")


def test_vanilla_stats_match_baseline():
    """卡池里的白板数值必须等于手感表（或该费的备选身材）"""
    van = [c for c in POOL.values() if c.get("vanilla")]
    bad = []
    for c in van:
        a, h, o = V.vanilla_stats(c["unit_type"], c["cost"])
        alt = V.ALT_TABLE.get(c["unit_type"], {}).get(c["cost"])
        if (c["atk"], c["hp"], c["op_cost"]) != (a, h, o) and (c["atk"], c["hp"]) != alt:
            bad.append((c["name"], c["atk"], c["hp"], a, h))
    check(not bad, f"全部 {len(van)} 张白板数值命中手感表"
                   + (f"（异常 {bad[:2]}）" if bad else ""))


def test_vanilla_names():
    """白板卡名：主国用专属番号，盟国用「简称·番号」"""
    van = [c for c in POOL.values() if c.get("vanilla")]
    main_codes = {n["code"] for n in C.nations_of(R.TIER_MAIN)}
    named = 0
    for c in van:
        pool = (V.MAIN_NAMES.get(c["country"], {}).get(c["unit_type"])
                or V.GENERIC_NAMES[c["unit_type"]])
        if any(c["name"].startswith(p) or p in c["name"] for p in pool):
            named += 1
    check(named == len(van), f"全部 {len(van)} 张白板卡名来自番号库（{named}）")
    check(all("（战术指令）" not in c["name"] for c in van), "白板卡名无冗余后缀标签")


def test_vanilla_cost_cap():
    """
    KARDS：最高费的白板就是 4 费。
    5 费及以上的单位必定带关键词或效果，不允许出现高价白板。
    """
    van = [c for c in POOL.values() if c.get("vanilla")]
    over = [c for c in van if c["cost"] > V.MAX_VANILLA_COST]
    check(not over, f"全部 {len(van)} 张白板费用 ≤ {V.MAX_VANILLA_COST}"
                    + (f"（越界 {[(c['name'], c['cost']) for c in over[:3]]}）" if over else ""))
    # 反向：5 费以上的普通单位必须带词条或效果
    hi = [c for c in POOL.values()
          if c.get("kind") == R.KIND_UNIT and c["cost"] > V.MAX_VANILLA_COST]
    def _has_ability(c):
        # 词条 / 效果脚本 / 卡面被动字段都算「有能力」，只有纯白板才算裸卡
        return bool(c.get("keywords") or c.get("effects") or c.get("damage_mul")
                    or c.get("aura") or c.get("pierce_armor") or c.get("vs_air_atk")
                    or c.get("vs_type_bonus") or c.get("if_undamaged")
                    or c.get("hand_cost_aura") or c.get("hq_immune_enemy_turn")
                    or c.get("untargetable_by_orders")
                    or c.get("untargetable_in_support"))

    blank = [c for c in hi if not _has_ability(c)]
    check(not blank, f"{len(hi)} 张 5 费以上单位全部带词条或效果"
                     + (f"（裸卡 {[(c['name'], c['cost']) for c in blank[:3]]}）" if blank else ""))
    check(any(c["rarity"] == "standard" for c in hi),
          "5 费以上包含普通稀有度单位（它们已被强制补词条）")


def test_vanilla_weight_dist():
    """白板集中在中低费（权重低档更多）"""
    van = [c for c in POOL.values() if c.get("vanilla")]
    low = sum(1 for c in van if c["cost"] <= 4)
    check(low == len(van),
          f"白板 {low}/{len(van)} 张在 4 费及以下（100%，白板封顶 4 费）")


def test_kards_ref():
    """六个主国都有 KARDS 玩法参照"""
    main = C.nations_of(R.TIER_MAIN)
    ok = all(n.get("kards") for n in main)
    check(ok, "六个主国均带 kards 玩法参照字段")
    for n in main:
        ref = V.KARDS_REF.get(n["code"])
        check(ref is not None, f"{n['short']} → KARDS {n['kards']['ref']}"
                               + (f"（{ref['play']}）" if ref else ""))


def test_gain_slot_cost():
    """跳 1 槽约 2 费"""
    from game.core import cardclass as CC
    cl = CC.ORDER_CLASS["gain_slot"]
    for w in (1.0, 2.0, 3.0, 4.0):
        check(cl["cost"][w] <= 3, f"扩张指挥点槽 W{w:.0f} 费用 {cl['cost'][w]}（≈2 费）")
    check(cl["param"][5.0] == 1 and cl["cost"][5.0] <= 3,
          f"扩张指挥点槽 W5 费用 {cl['cost'][5.0]}（1 槽）")


# ------------------------------------------------------------------ 运行
for fn in [v for k, v in sorted(list(globals().items())) if k.startswith("test_")]:
    fn()

print(f"\n{len(PASS)}/{len(PASS) + len(FAIL)} 通过")
if FAIL:
    print("失败：")
    for f in FAIL:
        print("  ✗", f)
    sys.exit(1)
