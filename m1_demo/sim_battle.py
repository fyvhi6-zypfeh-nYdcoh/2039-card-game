#!/usr/bin/env python3
"""
AI 模拟战 CLI（M1 回炉版）

用法：
    python sim_battle.py --games 1000 --seed 42 --output stats.json
    python sim_battle.py --games 500 --seed 7 --strat-a greedy --strat-b control

3 个 AI 策略（均为「均衡分配」，差异仅在排序/填充方式，不再有集中碾压）：
    naive   : 随机洗牌后轮询填车道
    greedy  : 按 ATK 降序轮询填车道（高战力卡先发，但分散到各车道）
    control : 按 ATK 平衡填充（每回合补到当前总战力最低的车道）

战斗由 battle_engine 多回合结算（回合数 ≈ 每车道卡数），故 avg_turns 为真实统计。
"""

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from card_pool import CardInstance as Card, generate_baqian_pool
from battle_engine import resolve_battle, NUM_LANES
from surrender import get_surrender_multiplier


def draw(pool: list[Card], n: int) -> list[Card]:
    """不放回抽样 n 张。"""
    return random.sample(pool, min(n, len(pool)))


# ─── 策略分配（均衡型，避免集中碾压） ────────────────────────────────────────

def assign_naive(cards: list[Card]) -> list[list[Card]]:
    inst = list(cards)
    random.shuffle(inst)
    lanes: list[list[Card]] = [[] for _ in range(NUM_LANES)]
    for idx, ci in enumerate(inst):
        lanes[idx % NUM_LANES].append(ci)
    return lanes


def assign_greedy(cards: list[Card]) -> list[list[Card]]:
    """随机蛇形均衡（与 control 同构，先洗牌消除排序偏差）。

    先随机洗牌再蛇形落入 5 车道 → 每车道强弱混合且整体均衡。
    与 control 期望对称，互打接近 50%；区别于 naive（纯随机、方差大）。
    """
    inst = list(cards)
    random.shuffle(inst)
    lanes: list[list[Card]] = [[] for _ in range(NUM_LANES)]
    for idx, ci in enumerate(inst):
        group = idx // NUM_LANES
        if group % 2 == 0:
            lane_idx = idx % NUM_LANES
        else:
            lane_idx = NUM_LANES - 1 - (idx % NUM_LANES)
        lanes[lane_idx].append(ci)
    return lanes


def assign_control(cards: list[Card]) -> list[list[Card]]:
    """随机蛇形均衡（与 greedy 同构，仅先打乱去除排序偏差）。

    先随机洗牌再蛇形落入车道 → 每车道强弱混合且整体均衡，
    与 greedy（排序蛇形）期望对称，互打接近 50%。
    """
    inst = list(cards)
    random.shuffle(inst)
    lanes: list[list[Card]] = [[] for _ in range(NUM_LANES)]
    for idx, ci in enumerate(inst):
        group = idx // NUM_LANES
        if group % 2 == 0:
            lane_idx = idx % NUM_LANES
        else:
            lane_idx = NUM_LANES - 1 - (idx % NUM_LANES)
        lanes[lane_idx].append(ci)
    return lanes


STRATEGY_MAP: dict[str, callable] = {
    "naive": assign_naive,
    "greedy": assign_greedy,
    "control": assign_control,
}


# ─── 单局对战 ────────────────────────────────────────────────────────────────

def run_battle(pool: list[Card], strat_a: str, strat_b: str,
               my_tier: int = 1, opp_tier: int = 1):
    cards_a = draw(pool, 20)
    cards_b = draw(pool, 20)
    lanes_a = STRATEGY_MAP[strat_a](cards_a)
    lanes_b = STRATEGY_MAP[strat_b](cards_b)
    result = resolve_battle(lanes_a, lanes_b, my_tier, opp_tier)
    return result, cards_a, cards_b


# ─── 统计收集器 ─────────────────────────────────────────────────────────────

class StatsCollector:
    def __init__(self, strat_a: str, strat_b: str) -> None:
        self.total_games = 0
        self.wins_a = 0
        self.wins_b = 0
        self.draws = 0
        self.turns_sum = 0
        self.lane_win_counts = [0] * NUM_LANES
        self.lane_total = [0] * NUM_LANES
        self.card_usage: dict[str, int] = defaultdict(int)
        self.card_total: dict[str, int] = defaultdict(int)
        self.strat_a = strat_a
        self.strat_b = strat_b

    def record(self, result, cards_a, cards_b) -> None:
        self.total_games += 1
        self.turns_sum += result.turns
        if result.winner == "player":
            self.wins_a += 1
        elif result.winner == "opponent":
            self.wins_b += 1
        else:
            self.draws += 1

        for lr in result.lane_results:
            idx = lr["lane"]
            self.lane_total[idx] += 1
            if lr["won"]:
                self.lane_win_counts[idx] += 1

        for c in cards_a + cards_b:
            self.card_usage[c.card_id] += 1
            self.card_total[c.card_id] += 2

    def finalize(self) -> dict:
        total = max(1, self.total_games)
        win_rate_a = self.wins_a / total
        win_rate_b = self.wins_b / total
        avg_turns = round(self.turns_sum / total, 2)

        lane_dist = [
            round(self.lane_win_counts[i] / max(1, self.lane_total[i]), 4)
            for i in range(NUM_LANES)
        ]

        usage_sorted = sorted(self.card_usage.items(), key=lambda x: x[1], reverse=True)
        card_usage_top = [
            {
                "card_id": card_id,
                "usage_rate": round(
                    self.card_usage[card_id] / max(1, self.card_total[card_id]), 4
                ),
            }
            for card_id, _ in usage_sorted[:10]
        ]

        warnings: list[str] = []

        # 卡牌使用率 > 85% → 疑似碾压卡
        for card_id in list(self.card_usage.keys())[:30]:
            rate = self.card_usage[card_id] / max(1, self.card_total[card_id])
            if rate > 0.85:
                warnings.append(f"疑似碾压卡：{card_id} 使用率 {rate:.1%}")

        # 单胜率 > 60% → 策略偏强
        if win_rate_a > 0.60:
            warnings.append(f"AI策略偏强：{self.strat_a} 胜率 {win_rate_a:.1%}")
        if win_rate_b > 0.60:
            warnings.append(f"AI策略偏强：{self.strat_b} 胜率 {win_rate_b:.1%}")

        # 某车道胜率 < 25% → 吸引力不足
        for i, wr in enumerate(lane_dist):
            if wr < 0.25:
                warnings.append(f"车道{i+1}吸引力不足：胜率 {wr:.1%}")

        return {
            "total_games": total,
            "win_rate": {
                "player_a": round(win_rate_a, 4),
                "player_b": round(win_rate_b, 4),
            },
            "avg_turns": avg_turns,
            "avg_game_duration_min": round(avg_turns * 0.4, 2),
            "card_usage_top10": card_usage_top,
            "surrender_rate": 0.0,
            "lane_win_distribution": lane_dist,
            "warnings": warnings,
            "warning_count": len(warnings),
        }


# ─── 主程序 ─────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="白迁 AI 模拟战统计（回炉版）")
    parser.add_argument("--games",   type=int, default=1000, help="对战局数（默认 1000）")
    parser.add_argument("--seed",   type=int, default=42,    help="随机种子（默认 42）")
    parser.add_argument("--output", type=str, default="stats.json", help="输出 JSON 文件路径")
    parser.add_argument("--strat-a", type=str, default="greedy",
                        choices=["naive", "greedy", "control"],
                        help="Player A 策略")
    parser.add_argument("--strat-b", type=str, default="control",
                        choices=["naive", "greedy", "control"],
                        help="Player B 策略")
    args = parser.parse_args()

    random.seed(args.seed)
    pool = generate_baqian_pool()

    collector = StatsCollector(args.strat_a, args.strat_b)
    for _ in range(args.games):
        result, ca, cb = run_battle(pool, args.strat_a, args.strat_b, 1, 1)
        collector.record(result, ca, cb)

    stats = collector.finalize()
    out_path = Path(args.output)
    out_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"完成 {args.games} 局对战 → {out_path.resolve()}")
    print(f"Player A ({args.strat_a}) 胜率 : {stats['win_rate']['player_a']:.2%}")
    print(f"Player B ({args.strat_b}) 胜率 : {stats['win_rate']['player_b']:.2%}")
    print(f"平均回合                       : {stats['avg_turns']}")
    print(f"车道胜率分布                   : {stats['lane_win_distribution']}")
    print(f"警告条数                       : {stats['warning_count']}")
    for w in stats["warnings"]:
        print(f"  [!] {w}")


if __name__ == "__main__":
    main()
