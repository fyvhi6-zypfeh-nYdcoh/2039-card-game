# -*- coding: utf-8 -*-
"""
2039 v2 卡组构筑与合法性校验
=============================
规则：
  · 1 个主国（必选），总部固定为该主国总部
  · 除主国外最多再带 2 个盟国（副国已整体移除）
  · 主国卡 ≥ 20 张，盟国卡 ≤ 15 张，合计 40 张（总部另计）
  · 同名卡上限：精英 1 / 特殊 2 / 优秀 3 / 普通 4
"""

import random
from collections import Counter

from . import rules as R
from . import countries as C


class DeckError(Exception):
    pass


# ------------------------------------------------------------------ 载入卡池
def load_pool(path: str = None) -> dict:
    import json, os
    if path is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "..", "data", "cards_v2.json")
    with open(path, encoding="utf-8") as f:
        cards = json.load(f)
    return {c["id"]: c for c in cards}


# ------------------------------------------------------------------ 校验
def validate(deck: dict, pool: dict) -> dict:
    """
    deck = {"hq": "<card_id>", "main": "<country_code>", "cards": ["<card_id>", ...]}
    返回 {"ok": bool, "errors": [...], "stats": {...}}
    """
    errors: list = []
    hq_id = deck.get("hq")
    main = deck.get("main")
    card_ids = list(deck.get("cards", []))

    # --- 总部 ---
    hq = pool.get(hq_id)
    if not hq or hq["kind"] != R.KIND_HQ:
        errors.append("卡组必须包含 1 张总部卡")
        hq = None
    elif hq["country"] != main:
        errors.append(f"总部「{hq['name']}」不属于主国 {main}")

    # --- 主国 ---
    nat = C.NATION_BY_CODE.get(main)
    if nat is None:
        errors.append(f"未知国家代码 {main}")
    elif nat["tier"] != R.TIER_MAIN:
        errors.append(f"「{nat['name']}」不是主国，不能作为卡组主国")

    # --- 张数 ---
    if len(card_ids) != R.DECK_SIZE:
        errors.append(f"卡组必须是 {R.DECK_SIZE} 张战斗卡，当前 {len(card_ids)} 张")

    # --- 逐张检查 ---
    counters = Counter(card_ids)
    by_tier = Counter()
    other_nations = set()
    total_cost = 0
    weights = []
    # 同名统计按「卡名」而不是 id：防止同名不同 id（手工卡覆盖、重复导入）绕过上限
    by_name = Counter()
    name_card = {}
    for cid, n in counters.items():
        card = pool.get(cid)
        if card is None:
            errors.append(f"卡池中不存在的卡：{cid}")
            continue
        if card["kind"] == R.KIND_HQ:
            errors.append(f"总部卡「{card['name']}」不能作为战斗卡加入卡组")
            continue
        by_name[card["name"]] += n
        name_card.setdefault(card["name"], card)
        cnat = C.NATION_BY_CODE.get(card["country"])
        tier = cnat["tier"] if cnat else card["tier"]
        by_tier[tier] += n
        if card["country"] != main:
            other_nations.add(card["country"])
        total_cost += card["cost"] * n
        if card["weight"]:
            weights.extend([card["weight"]] * n)

    # --- 同名上限：精英 1 / 特殊 2 / 优秀 3 / 普通 4 ---
    hard: list = []          # 硬性违规（超限）：保存与开局都要拦
    for nm, n in by_name.items():
        card = name_card[nm]
        cap = R.max_copies(card["rarity"])
        if n > cap:
            msg = (f"「{nm}」({R.rarity_name(card['rarity'])}) 同名最多 {cap} 张，"
                   f"当前 {n} 张")
            hard.append(msg)
            errors.append(msg)

    # --- 国家数量 ---
    if len(other_nations) > R.DECK_OTHER_NATIONS:
        errors.append(
            f"除主国外最多只能带 {R.DECK_OTHER_NATIONS} 个国家，当前 {len(other_nations)} 个："
            + "、".join((C.NATION_BY_CODE.get(c) or {}).get("name", c) for c in other_nations))

    # --- 配额 ---
    main_n = by_tier.get(R.TIER_MAIN, 0)
    ally_n = by_tier.get(R.TIER_ALLY, 0)
    minor_n = by_tier.get(R.TIER_MINOR, 0)
    if main_n < R.DECK_MAIN_MIN:
        errors.append(f"主国卡至少 {R.DECK_MAIN_MIN} 张，当前 {main_n} 张")
    if ally_n > R.DECK_ALLY_MAX:
        errors.append(f"盟国卡最多 {R.DECK_ALLY_MAX} 张，当前 {ally_n} 张")
    if minor_n:
        errors.append(f"副国已整体移除，卡组中仍有 {minor_n} 张副国卡")

    avg_cost = round(total_cost / max(1, len(card_ids)), 2)
    br = deck_weight_rating(weights)

    return {
        "ok": not errors,
        "errors": errors,
        "hard": hard,          # 硬性违规（同名超限）——保存/开局必须拦
        "stats": {
            "total": len(card_ids),
            "main_cards": main_n,
            "ally_cards": ally_n,
            "minor_cards": minor_n,
            "other_nations": sorted(other_nations),
            "avg_cost": avg_cost,
            "weight_rating": br,
            "unit_count": sum(n for cid, n in counters.items()
                              if pool.get(cid, {}).get("kind") == R.KIND_UNIT),
        },
    }


def deck_weight_rating(weights) -> float:
    """
    卡组权重分（类似战雷 BR，用于分房）。
    取「最高权重」与「平均权重」的中值，保留 1 位小数。
    """
    if not weights:
        return 1.0
    mx, avg = max(weights), sum(weights) / len(weights)
    return round((mx + avg) / 2, 1)


def sanitize(deck: dict, pool: dict) -> tuple:
    """
    把「不该进卡组 / 超过同名上限」的卡裁掉，返回 (新卡组, 说明列表)。
    用于开局：任何来源的卡组（历史存档、手改 JSON、旧客户端）都不会带着
    3 张金卡上桌。
    """
    cards = list(deck.get("cards") or [])
    out: list = []
    used = Counter()
    notes: list = []
    for cid in cards:
        c = pool.get(cid)
        if c is None:
            notes.append(f"移除卡池中不存在的卡（{cid}）")
            continue
        if c["kind"] == R.KIND_HQ:
            notes.append(f"移除误入的总部卡「{c['name']}」")
            continue
        cap = R.max_copies(c["rarity"])
        if used[c["name"]] >= cap:
            notes.append(f"「{c['name']}」超过同名上限 {cap} 张，已裁掉多余复本")
            continue
        used[c["name"]] += 1
        out.append(cid)
    new = dict(deck)
    new["cards"] = out
    if new.get("hq") not in pool:
        new["hq"] = f"hq_{new.get('main')}"
    return new, notes


# ------------------------------------------------------------------ 自动构筑
# 40 张卡组的费用曲线（KARDS 实战曲线：以 2-4 费为主）
CURVE = [1] * 4 + [2] * 7 + [3] * 9 + [4] * 8 + [5] * 6 + [6] * 4 + [7] * 2


def auto_build(main: str, pool: dict, allies: list = None, minors: list = None,
               seed: int = None, target_size: int = R.DECK_SIZE) -> dict:
    """按合法性规则 + 费用曲线自动生成一套卡组（用于 AI / 演示）
    minors 参数仅为兼容旧调用保留，副国已移除，传入内容一律忽略。
    """
    rng = random.Random(seed)
    allies = list(allies or [])[:2]

    hq_id = f"hq_{main}"
    n_ally = min(R.DECK_ALLY_MAX, 12 if allies else 0)
    n_main = max(R.DECK_MAIN_MIN, target_size - n_ally)

    # 各国预算
    budget = {main: n_main}
    for c in allies:
        budget[c] = n_ally // len(allies)

    # 候选卡池（按国家）
    cand = {}
    for code in budget:
        cand[code] = [c for c in pool.values()
                      if c["country"] == code and c["kind"] != R.KIND_HQ]
        rng.shuffle(cand[code])

    used = Counter()
    cards: list = []
    curve = CURVE[:target_size]
    rng.shuffle(curve)
    curve.sort()
    # 种类配比：单位约 26、指令 10、反制 4
    kind_plan = ([R.KIND_UNIT] * 26 + [R.KIND_ORDER] * 10 + [R.KIND_COUNTER] * 4)[:target_size]
    rng.shuffle(kind_plan)

    for slot, want in enumerate(curve):
        want_kind = kind_plan[slot]
        # 在仍有预算的国家里，挑一张费用最接近 want 的卡（同种类优先）
        best, best_key = None, None
        for code, left in budget.items():
            if left <= 0:
                continue
            for c in cand[code]:
                if used[c["name"]] >= R.max_copies(c["rarity"]):
                    continue
                key = (0 if c["kind"] == want_kind else 1, abs(c["cost"] - want),
                       rng.random())
                if best_key is None or key < best_key:
                    best, best_key, best_code = c, key, code
        if best is None:
            # 兜底：任意还可用的卡
            for code, left in budget.items():
                if left <= 0:
                    continue
                for c in cand[code]:
                    if used[c["name"]] < R.max_copies(c["rarity"]):
                        best, best_code = c, code
                        break
                if best:
                    break
        if best is None:
            break
        cards.append(best["id"])
        used[best["name"]] += 1
        budget[best_code] -= 1

    # 补齐到目标张数
    for code, left in budget.items():
        if left <= 0:
            continue
        for c in cand[code]:
            if left <= 0:
                break
            if used[c["name"]] < R.max_copies(c["rarity"]):
                cards.append(c["id"])
                used[c["name"]] += 1
                left -= 1
    cards = cards[:target_size]
    return {"hq": hq_id, "main": main, "cards": cards,
            "allies": allies, "minors": []}


def deck_to_cards(deck: dict, pool: dict) -> list:
    """展开为卡牌对象列表（总部在前）"""
    out = []
    if deck.get("hq"):
        out.append(pool[deck["hq"]])
    out += [pool[c] for c in deck["cards"] if c in pool]
    return out


def summarize(deck: dict, pool: dict) -> str:
    v = validate(deck, pool)
    s = v["stats"]
    nat = C.NATION_BY_CODE.get(deck.get("main"), {})
    lines = [f"主国：{nat.get('name', '?')}　总部：{pool.get(deck.get('hq'), {}).get('name', '?')}",
             f"张数 {s['total']}/{R.DECK_SIZE}　主国 {s['main_cards']} / 盟国 {s['ally_cards']}",
             f"平均费用 {s['avg_cost']}　单位 {s['unit_count']} 张　权重分 {s['weight_rating']}"]
    if v["errors"]:
        lines.append("✗ " + "；".join(v["errors"]))
    else:
        lines.append("✓ 卡组合法")
    return "\n".join(lines)
