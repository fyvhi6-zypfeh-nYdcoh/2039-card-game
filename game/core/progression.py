# -*- coding: utf-8 -*-
"""
2039 v2 研发点 / 权重解锁 / 卡包 / 收藏
=============================
· 研发点（RP）由对战获得，按主国分别累计（战雷式科技树）
· RP 达到阈值即解锁下一「权重」等级的卡包：权重1.0 → 2.0 → 3.0 → 4.0 → 5.0
· 收藏无限趋近 KARDS：开包得卡、副本计数、超上限副本自动分解、可用军械资源合成
"""

import json
import os
import random
from dataclasses import dataclass, field

from . import rules as R
from . import countries as C
from . import deck as D

# ------------------------------------------------------------------ 卡包稀有度概率（按权重）
# 设计约定（用户指定）：
#   · 精英为最高稀有度，每「张」出现概率固定 3%（不随权重浮动）
#     → 每包 5 张，出精英的期望 = 1-(1-0.03)^5 ≈ 14.1%，约 7 包出 1 张精英
#   · 每包必出至少 1 张「优秀」及以上（limited / special / elite）的保底（第 5 张兜底）
#   · 权重越高，特殊/优秀占比越高（普通占比下降）
PACK_ODDS = {
    1.0: {"elite": 0.03, "special": 0.10, "limited": 0.25, "standard": 0.62},
    2.0: {"elite": 0.03, "special": 0.11, "limited": 0.27, "standard": 0.59},
    3.0: {"elite": 0.03, "special": 0.12, "limited": 0.29, "standard": 0.56},
    4.0: {"elite": 0.03, "special": 0.14, "limited": 0.30, "standard": 0.53},
    5.0: {"elite": 0.03, "special": 0.16, "limited": 0.31, "standard": 0.50},
}

# 保底：第 N 张（0-based，即第 5 张）若前 4 张没出「优秀+」，强制补一张
PITY_INDEX = R.PACK_SIZE - 1
PITY_RARITIES = ("limited", "special", "elite")
# 保底张的稀有度权重——刻意让「优秀」占大头，避免保底把精英概率抬太高
PITY_WEIGHTS = {"limited": 0.80, "special": 0.17, "elite": 0.03}


def pack_elite_expectation() -> float:
    """一包 5 张中至少出 1 张精英的概率"""
    return 1 - (1 - PACK_ODDS[1.0]["elite"]) ** R.PACK_SIZE


@dataclass
class Profile:
    user: str = "commander"
    currency: int = 600          # 通用货币（万无黑币）
    scrap: int = 0               # 军械资源（分解获得）
    rp: dict = field(default_factory=dict)      # {主国code: 累计研发点}
    collection: dict = field(default_factory=dict)  # {card_id: 持有副本数}
    stats: dict = field(default_factory=lambda: {"games": 0, "wins": 0})
    newbie: dict = field(default_factory=dict)       # 新手任务进度（game/core/newbie.py 管理）

    # ---------------- 研发点 ----------------
    def add_rp(self, nation: str, amount: int):
        self.rp[nation] = self.rp.get(nation, 0) + max(0, int(amount))

    def rp_of(self, nation: str) -> int:
        return self.rp.get(nation, 0)

    def unlocked_weight(self, nation: str) -> float:
        """当前已解锁的最高权重"""
        cur = 1.0
        rp = self.rp_of(nation)
        for w in R.WEIGHTS:
            if rp >= R.RESEARCH_THRESHOLDS[w]:
                cur = w
        return cur

    def next_unlock(self, nation: str) -> dict:
        cur = self.unlocked_weight(nation)
        for w in R.WEIGHTS:
            if w > cur:
                need = R.RESEARCH_THRESHOLDS[w]
                return {"weight": w, "need": need, "have": self.rp_of(nation),
                        "remain": max(0, need - self.rp_of(nation))}
        return {"weight": None, "need": 0, "have": self.rp_of(nation), "remain": 0}

    # ---------------- 收藏 ----------------
    def copies(self, card_id: str) -> int:
        return self.collection.get(card_id, 0)

    def add_card(self, card_id: str, pool: dict) -> dict:
        """加入一张卡；超过可携带上限则自动分解为军械资源"""
        cap = R.max_copies(pool[card_id]["rarity"])
        have = self.copies(card_id)
        if have >= cap:
            gain = R.SCRAP_VALUE[pool[card_id]["rarity"]]
            self.scrap += gain
            return {"card": pool[card_id], "dup": True, "scrap": gain}
        self.collection[card_id] = have + 1
        return {"card": pool[card_id], "dup": False, "scrap": 0}

    def craft(self, card_id: str, pool: dict) -> tuple:
        card = pool.get(card_id)
        if not card:
            return False, "卡池中没有这张卡"
        if self.copies(card_id) >= R.max_copies(card["rarity"]):
            return False, "已达到可携带上限"
        cost = R.CRAFT_COST[card["rarity"]]
        if self.scrap < cost:
            return False, f"军械资源不足（需要 {cost}，当前 {self.scrap}）"
        self.scrap -= cost
        self.collection[card_id] = self.copies(card_id) + 1
        return True, f"合成成功，消耗 {cost} 军械资源"

    def disenchant(self, card_id: str, pool: dict) -> tuple:
        if self.copies(card_id) <= 0:
            return False, "你没有这张卡"
        card = pool[card_id]
        self.collection[card_id] -= 1
        gain = R.SCRAP_VALUE[card["rarity"]] // 2
        self.scrap += gain
        return True, f"分解获得 {gain} 军械资源"


# ------------------------------------------------------------------ 对战结算
def settle_battle(profile: Profile, won: bool, nation: str, kills: int = 0,
                  hq_damage: int = 0, first_win: bool = False) -> dict:
    rp = (R.RP_WIN if won else R.RP_LOSS)
    rp += kills * R.RP_PER_KILL + hq_damage * R.RP_PER_HQ_DAMAGE
    if won and first_win:
        rp += R.RP_FIRST_WIN_OF_DAY
    profile.add_rp(nation, rp)
    coins = R.COIN_WIN if won else R.COIN_LOSS
    profile.currency += coins
    profile.stats["games"] += 1
    profile.stats["wins"] += 1 if won else 0
    return {"rp": rp, "coins": coins, "nation": nation,
            "unlocked_weight": profile.unlocked_weight(nation),
            "next": profile.next_unlock(nation)}


# ------------------------------------------------------------------ 开包
def _bucket(weight: float, nation_code: str, pool: dict,
            profile: "Profile" = None, exclude_maxed: bool = True):
    """
    按权重与国家筛选卡池，返回 {稀有度: [卡]}。
    重复规则（KARDS 式）：
      · 未满可携带上限的卡，始终可能再次开出——同一包里出两张相同的普通卡是允许的；
      · 一旦某张卡达到上限（普通 4 / 优秀 3 / 特殊 2 / 精英 1），它就从候选池中移除，
        不会再被开到（也不会再被浪费）；
      · 若某稀有度整档都已满，则回退到该稀有度全部卡（开到即自动分解为军械资源）。
    """
    by_rarity = {"elite": [], "special": [], "limited": [], "standard": []}
    full = {"elite": [], "special": [], "limited": [], "standard": []}
    for c in pool.values():
        if c["kind"] == R.KIND_HQ or c["weight"] != weight:
            continue
        if nation_code and c["country"] != nation_code:
            continue
        rar = c["rarity"]
        full[rar].append(c)
        if exclude_maxed and profile is not None:
            if profile.copies(c["id"]) < R.max_copies(rar):
                by_rarity[rar].append(c)
        else:
            by_rarity[rar].append(c)
    # 空档回退：该稀有度已全部集满时允许重复（自动分解）
    for rar in by_rarity:
        if not by_rarity[rar]:
            by_rarity[rar] = full[rar]
    return by_rarity


def _pool_for(weight: float, nation_code: str, pool: dict,
              profile: "Profile" = None) -> dict:
    return _bucket(weight, nation_code, pool, profile, exclude_maxed=True)


def open_pack(profile: Profile, pool: dict, weight: float, nation_code: str = None,
              seed: int = None) -> dict:
    """
    开一包「权重 X 卡包」。若指定 nation_code 则为该国卡包（价格更高）。
    5 张/包：精英 3%/张、第 5 张保底优秀+；已满上限的卡不再出现。
    """
    rng = random.Random(seed if seed is not None else random.randrange(10 ** 9))
    price = R.PACK_NATION_PRICE if nation_code else R.PACK_PRICE
    if weight > profile.unlocked_weight(nation_code or "baqian"):
        return {"ok": False, "msg": f"权重 {weight:.1f} 卡包尚未解锁"}
    if profile.currency < price:
        return {"ok": False, "msg": f"{R.CURRENCY_NAME}不足（需要 {price}，当前 {profile.currency}）"}

    profile.currency -= price
    buckets = _pool_for(weight, nation_code, pool, profile)
    odds = PACK_ODDS[weight]
    results = []
    pity_used = False
    for i in range(R.PACK_SIZE):
        # 保底：第 5 张时若前 4 张没有「优秀及以上」，强制补一张优秀+
        if i == PITY_INDEX and not any(
                r["card"]["rarity"] in PITY_RARITIES for r in results):
            keys = [k for k in PITY_RARITIES if buckets.get(k)]
            if keys:
                pick = rng.choices(keys, weights=[PITY_WEIGHTS[k] for k in keys], k=1)[0]
            else:
                pick = "standard"
            pity_used = True
        else:
            ks = list(odds.keys())
            pick = rng.choices(ks, weights=[odds[k] for k in ks], k=1)[0]
        cand = buckets.get(pick) or buckets.get("limited") or buckets.get("standard")
        if not cand:
            continue
        # 保底张优先从「还差副本」的卡里出
        if pity_used:
            need = [c for c in cand if profile.copies(c["id"]) < R.max_copies(c["rarity"])]
            if need:
                cand = need
        card = rng.choice(cand)
        results.append(profile.add_card(card["id"], pool))

    return {"ok": True, "weight": weight, "nation": nation_code,
            "price": price, "cards": results, "pity": pity_used,
            "currency": profile.currency, "scrap": profile.scrap}


# ------------------------------------------------------------------ 概率自检
def simulate_packs(pool: dict, weight: float = 1.0, nation_code: str = None,
                   n: int = 20000, seed: int = 7) -> dict:
    """蒙特卡洛模拟开包，用于校验概率（不写入任何档案）"""
    rng = random.Random(seed)
    probe = Profile()
    buckets = _bucket(weight, nation_code, pool, None, exclude_maxed=False)
    odds = PACK_ODDS[weight]
    cnt = {"elite": 0, "special": 0, "limited": 0, "standard": 0}
    packs_with_elite = 0
    packs_without_pity = 0
    for _ in range(n):
        got = []
        for i in range(R.PACK_SIZE):
            if i == PITY_INDEX and not any(g in PITY_RARITIES for g in got):
                keys = [k for k in PITY_RARITIES if buckets.get(k)]
                pick = (rng.choices(keys, weights=[PITY_WEIGHTS[k] for k in keys], k=1)[0]
                        if keys else "standard")
            else:
                ks = list(odds.keys())
                pick = rng.choices(ks, weights=[odds[k] for k in ks], k=1)[0]
            cand = buckets.get(pick) or buckets.get("standard")
            got.append(pick if cand else "standard")
        for g in got:
            cnt[g] += 1
        if "elite" in got:
            packs_with_elite += 1
        if not any(g in PITY_RARITIES for g in got):
            packs_without_pity += 1
    total = n * R.PACK_SIZE
    return {"packs": n, "per_card": {k: round(v * 100 / total, 2) for k, v in cnt.items()},
            "pack_with_elite_pct": round(packs_with_elite * 100 / n, 2),
            "pack_without_pity_pct": round(packs_without_pity * 100 / n, 2),
            "weight": weight}


# ------------------------------------------------------------------ 收藏进度
def collection_progress(profile: Profile, pool: dict, nation_code: str = None) -> dict:
    total = have = 0
    by_weight = {}
    for c in pool.values():
        if c["kind"] == R.KIND_HQ:
            continue
        if nation_code and c["country"] != nation_code:
            continue
        w = c["weight"]
        d = by_weight.setdefault(w, {"total": 0, "have": 0})
        d["total"] += 1
        total += 1
        if profile.copies(c["id"]) > 0:
            d["have"] += 1
            have += 1
    return {"total": total, "have": have,
            "percent": round(have * 100 / max(1, total), 1),
            "by_weight": {str(k): v for k, v in sorted(by_weight.items())}}


# ------------------------------------------------------------------ 持久化
def save_profile(profile: Profile, path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile.__dict__, f, ensure_ascii=False, indent=1)


def load_profile(path: str) -> Profile:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return Profile(**{k: v for k, v in d.items()
                          if k in ("user", "currency", "scrap", "rp", "collection", "stats", "newbie")})
    return Profile()


if __name__ == "__main__":
    pool = D.load_pool()
    pf = Profile()
    print("初始解锁权重", pf.unlocked_weight("baqian"), pf.next_unlock("baqian"))
    r = open_pack(pf, pool, 1.0, seed=1)
    for x in r["cards"]:
        print(" ", x["card"]["name"], x["card"]["rarity"], "重复" if x["dup"] else "new")
    print(settle_battle(pf, True, "baqian", kills=4, hq_damage=20))
    print("解锁权重", pf.unlocked_weight("baqian"))
    print(collection_progress(pf, pool, "baqian"))

    print("\n=== 卡包概率自检（每包 5 张）===")
    for w in R.WEIGHTS:
        s = simulate_packs(pool, w, n=20000)
        print(f" 权重{w:.1f}  每张: {s['per_card']}")
        print(f"         每包含精英 {s['pack_with_elite_pct']}%  "
              f"未触发保底 {s['pack_without_pity_pct']}%")

    # 重复规则：把某张普通卡刷到 4 张后应不再出现
    std = [c for c in pool.values()
           if c["kind"] == R.KIND_UNIT and c["rarity"] == "standard"
           and c["weight"] == 1.0 and (not "baqian" or True)][0]
    print(f"\n=== 重复规则：把「{std['name']}」刷到上限 ===")
    pf.collection.clear()
    for i in range(6):
        res = pf.add_card(std["id"], pool)
        print(f"  第{i + 1}次开到 -> 持有 {pf.copies(std['id'])} 张"
              f"{'（已满，自动分解 +' + str(res['scrap']) + '）' if res['dup'] else ''}")
    pf.collection.clear()
    pf.collection[std["id"]] = R.max_copies("standard")
    b = _pool_for(1.0, std["country"], pool, pf)
    print(f"  满 4 张后，它是否还在候选池中: "
          f"{any(c['id'] == std['id'] for c in b['standard'])}")
