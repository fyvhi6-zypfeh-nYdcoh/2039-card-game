# -*- coding: utf-8 -*-
"""
生成 6 套新手预设卡组（每个主国一套）
=====================================
要求：造价低（平均费用低、以 w1~w2 为主）、实用、各有流派。
产出：data/starter_decks.json
"""
import json
import os
import sys
from collections import Counter

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
from game.core import rules as R, deck as D, countries as C  # noqa: E402

POOL = D.load_pool(os.path.join(_ROOT, "data", "cards_v2.json"))

# 每套：主国 + 盟国 + 流派偏好关键词/单位类型 + 流派名与说明
PLANS = [
    {"key": "baqian_blitz", "main": "baqian", "allies": ["wuhei"],
     "name": "钢铁闪击", "style": "低费闪击 / 坦克空袭",
     "desc": "以 1~3 费闪击坦克和轰炸机抢节奏，前两回合就把单位推上前线；空袭警报与钢铁洪流保证手牌与指挥点续航。",
     "prefer_kw": ["blitz", "ambush"], "prefer_type": ["tank", "bomber", "fighter"],
     "max_cost": 5},
    {"key": "wuhei_fortress", "main": "wuhei", "allies": ["dalei"],
     "name": "堡垒反击", "style": "守护伏击 / 反制防守",
     "desc": "守护与伏击单位站住阵脚，靠反制炮击化解对手指令，稳住场面后以大怪反推。适合新手学习防守节奏。",
     "prefer_kw": ["guard", "ambush", "heavy_armor"], "prefer_type": ["infantry", "tank", "artillery"],
     "max_cost": 6},
    {"key": "najia_air", "main": "najia", "allies": ["yixiwei"],
     "name": "空中优势", "style": "战斗机群 / 制空压制",
     "desc": "大量战斗机与轰炸机控制任意阵线，拦截敌方轰炸机；配合闪击步兵抢前线，靠空中压制滚雪球。",
     "prefer_kw": ["blitz", "fury"], "prefer_type": ["fighter", "bomber"],
     "max_cost": 5},
    {"key": "dalei_rush", "main": "dalei", "allies": ["moguo"],
     "name": "潮涌快攻", "style": "低费铺场 / 山地推进",
     "desc": "1~3 费单位密集铺场，山地步兵互相叠加 +1/+1；低费指令清场与抽牌，快速建立场面优势。",
     "prefer_kw": ["mountain", "blitz", "ambush"], "prefer_type": ["infantry", "tank", "artillery"],
     "max_cost": 4, "unit_heavy": True, "max_orders": 8},
    {"key": "yixiwei_counter", "main": "yixiwei", "allies": ["baqian"],
     "name": "铁壁反制", "style": "反制控制 / 闪击抢线",
     "desc": "四种反制卡覆盖敌方指令、部署与攻击，配合闪击单位抢线；控制对手节奏的同时稳步铺场。",
     "prefer_kw": ["blitz", "fury"], "prefer_type": ["fighter", "infantry", "tank"],
     "max_cost": 5, "want_counters": True},
    {"key": "moguo_death", "main": "moguo", "allies": ["najia"],
     "name": "亡计海军", "style": "伏击烟幕 / 亡计交换",
     "desc": "伏击与烟幕单位保护战线，靠亡计与召集效果在交换中赚卡；低费指令补足解场与过牌。",
     "prefer_kw": ["ambush", "smokescreen", "fury"], "prefer_type": ["infantry", "bomber", "tank"],
     "max_cost": 5},
]


def score(card, plan):
    """流派适配打分：越高越优先"""
    s = 0.0
    # 造价低优先：费用越低分越高
    s += (10 - min(card["cost"], 8)) * 1.2
    # 低权重优先
    s += (6 - card["weight"] * 2) * 1.5
    # 流派关键词
    kws = card.get("keywords") or []
    for kw in kws:
        if kw in plan["prefer_kw"]:
            s += 4
    if card.get("unit_type") in plan["prefer_type"]:
        s += 3
    # 铺场流：单位大幅优先，指令压低；山地卡额外加权
    if plan.get("unit_heavy"):
        if card["kind"] == R.KIND_UNIT:
            s += 6
        if card["kind"] == R.KIND_ORDER:
            s -= 5
        if "mountain" in kws:
            s += 6
    if plan.get("want_counters") and card["kind"] == R.KIND_COUNTER:
        s += 5
    # 指令/反制适量有用
    if card["kind"] == R.KIND_ORDER:
        s += 1
    # 精英卡只留 1 张顶点，别太多
    if card["rarity"] == "elite":
        s -= 2
    return s


def build(plan):
    main = plan["main"]
    allies = plan["allies"]
    hq = f"hq_{main}"
    # 候选：主国 + 盟国，w<=2（造价低）。放宽费用上限到 6，保证单位数量够
    cands = []
    for c in POOL.values():
        if c["kind"] == R.KIND_HQ or c["weight"] > 2.0:
            continue
        if c["cost"] > 6:
            continue
        if c["country"] not in ([main] + allies):
            continue
        cands.append(c)
    cands.sort(key=lambda c: (-score(c, plan), c["cost"], c["id"]))

    # 张数预算：主国 30，盟国 10（合法且主国≥20、盟国≤15；副国已移除）
    budget = {main: 30, allies[0]: 10}
    used = Counter()
    cards = []
    kind_count = Counter()
    max_orders = plan.get("max_orders", 14)

    def try_fill(pool_list, enforce_cost=True):
        for c in pool_list:
            if len(cards) >= R.DECK_SIZE:
                return
            code = c["country"]
            if budget.get(code, 0) <= 0:
                continue
            if used[c["name"]] >= R.max_copies(c["rarity"]):
                continue
            # 指令数量上限；反制/单位不受限
            if c["kind"] == R.KIND_ORDER and kind_count[R.KIND_ORDER] >= max_orders:
                continue
            # 铺场流：单位不足 24 张前，指令再压一档
            if plan.get("unit_heavy") and c["kind"] == R.KIND_ORDER \
                    and kind_count.get(R.KIND_UNIT, 0) < 24 and kind_count[R.KIND_ORDER] >= 6:
                continue
            cards.append(c["id"])
            used[c["name"]] += 1
            kind_count[c["kind"]] += 1
            budget[code] -= 1

    try_fill(cands)
    # 补齐：主国预算没用完时，用剩余低费卡填上（跳过指令上限以凑满 40）
    if len(cards) < R.DECK_SIZE:
        leftover = [c for c in POOL.values()
                    if c["kind"] != R.KIND_HQ and c["country"] == main
                    and c["weight"] <= 2.0 and c["cost"] <= 6]
        leftover.sort(key=lambda c: (c["cost"], c["id"]))
        for c in leftover:
            if len(cards) >= R.DECK_SIZE:
                break
            if used[c["name"]] >= R.max_copies(c["rarity"]):
                continue
            cards.append(c["id"])
            used[c["name"]] += 1
    deck = {"hq": hq, "main": main, "cards": cards[:R.DECK_SIZE],
            "allies": allies}
    return deck


def main():
    out = []
    for plan in PLANS:
        deck = build(plan)
        v = D.validate(deck, POOL)
        stats = v["stats"]
        print(f"[{plan['name']}] {plan['main']} 合法={v['ok']} "
              f"张数={stats['total']} 主国={stats['main_cards']} "
              f"盟国={stats['ally_cards']} 均费={stats['avg_cost']} "
              f"权重={stats['weight_rating']} 单位={stats['unit_count']}")
        if v["errors"]:
            print("   ✗", "；".join(v["errors"][:4]))
        out.append({
            "key": plan["key"], "name": plan["name"], "style": plan["style"],
            "desc": plan["desc"], "main": plan["main"],
            "deck": deck, "validate": v,
        })
    path = os.path.join(_ROOT, "data", "starter_decks.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"\n已写出 {path}（{len(out)} 套）")


if __name__ == "__main__":
    main()
