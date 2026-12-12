# -*- coding: utf-8 -*-
"""
M4-A 6 档卡包配置 + 概率表（统一来源）
─────────────────────────────────────
决策 6（2026-09-05）已拍板：
  档位  名称   价格(万无黑元) 等级区间  每日限购  周限购  保底
  L1  基础包   50            L1-L2    10        -      -
  L2  标准包  100            L1-L4    10        -      -
  L3  稀有包  200            L3-L6     8        -      -
  L4  精英包  500            L4-L8     5        -      -
  L5  史诗包  800            L6-L8     3        30     20 包必 L8
  L6  终极包 2000            L8 only   1         7      5 包必 L8
"""

PACK_TIERS = [
    {"tier_id": 1, "name": "基础包", "price_wuhei": 50 * 10_000,
     "daily_limit": 10, "weekly_limit": 0, "guarantee_count": 0, "pool_source": "main"},
    {"tier_id": 2, "name": "标准包", "price_wuhei": 100 * 10_000,
     "daily_limit": 10, "weekly_limit": 0, "guarantee_count": 0, "pool_source": "main"},
    {"tier_id": 3, "name": "稀有包", "price_wuhei": 200 * 10_000,
     "daily_limit": 8, "weekly_limit": 0, "guarantee_count": 0, "pool_source": "main"},
    {"tier_id": 4, "name": "精英包", "price_wuhei": 500 * 10_000,
     "daily_limit": 5, "weekly_limit": 0, "guarantee_count": 0, "pool_source": "main"},
    {"tier_id": 5, "name": "史诗包", "price_wuhei": 800 * 10_000,
     "daily_limit": 3, "weekly_limit": 30, "guarantee_count": 20, "pool_source": "all"},
    {"tier_id": 6, "name": "终极包", "price_wuhei": 2000 * 10_000,
     "daily_limit": 1, "weekly_limit": 7, "guarantee_count": 5, "pool_source": "all"},
]

# 概率表（整数百分比，键=卡牌等级，值=百分比）
PACK_PROBABILITIES = {
    1: {1: 60, 2: 40},
    2: {1: 30, 2: 40, 3: 20, 4: 10},
    3: {3: 35, 4: 30, 5: 20, 6: 15},
    4: {4: 10, 5: 30, 6: 40, 7: 15, 8: 5},
    5: {6: 20, 7: 40, 8: 40},
    6: {8: 100},
}

# 每包卡牌数量
CARDS_PER_PACK = {1: 5, 2: 5, 3: 5, 4: 4, 5: 3, 6: 1}

TIER_BY_ID = {t["tier_id"]: t for t in PACK_TIERS}
VALID_TIER_IDS = set(TIER_BY_ID.keys())
