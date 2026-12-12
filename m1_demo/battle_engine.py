"""
battle_engine.py — 5 车道多回合对战引擎（M1 回炉版）

设计目标（对照 stats 红线）：
  * 多回合制：每车道逐卡出牌，回合数 ≈ 该车道卡数（默认每车道 4 张 → avg_turns≈4-6）
  * 车道公平：5 车道独立、对称结算，胜负由该车道有效战力决定，不偏向某车道
  * 科技修正：保留 get_tech_mod（T1 vs T4 → atk_mod=1.40）
  * 核打击：nuclear_card_used=True 直接判玩家胜

车道结算模型：
  - 每车道有「出牌队列」+「车道总 HP（卡 HP 之和）」
  - 每回合：双方在该车道各出 1 张队首卡，互相削对方车道 HP
  - 某车道一方 HP<=0 → 该车道分胜负；全部车道结束 → 多数车道胜者获胜
  - 卡牌用尽仍同 HP → 按剩余 HP 高者判胜（ATK 相等比 HP）
"""

import random
from dataclasses import dataclass
from typing import Optional

from card_pool import CardInstance

NUM_LANES = 5


def get_tech_mod(attacker_tier: int, defender_tier: int) -> tuple[float, float]:
    """
    科技等级修正（attacker 对 defender 的修正系数）。
    T1 vs T4 → atk_mod=1.40, hp_mod=1.20（来自 module_05 原版逻辑）
    """
    diff = defender_tier - attacker_tier
    atk_mod = max(0.5, 1.0 + diff * 0.1334)
    hp_mod  = max(0.6, 1.0 + diff * 0.05)
    return atk_mod, hp_mod


@dataclass
class BattleResult:
    winner: str
    player_wins: int
    opponent_wins: int
    win_type: Optional[str]
    lane_results: list[dict]
    player_total_hp: int
    opponent_total_hp: int
    turns: int


def resolve_battle(
    player_lanes: list[list],
    opponent_lanes: list[list],
    player_country_tier: int,
    opponent_country_tier: int,
    nuclear_card_used: bool = False,
    max_turns: int = 8,
) -> BattleResult:
    if nuclear_card_used:
        return BattleResult(
            winner="player", player_wins=5, opponent_wins=0,
            win_type="nuclear",
            lane_results=[{"lane": i, "player_atk": 0, "opp_atk": 0,
                           "player_hp": 0, "opp_hp": 0, "won": True}
                          for i in range(NUM_LANES)],
            player_total_hp=0, opponent_total_hp=0, turns=1,
        )

    # 混抽模型：双方卡池按交集等级(cap)抽，tech_mod 轻量
    # T1 vs T4 → cap=L2，纯卡池公平；tech_mod 给高 tier 微优 ×1.06
    diff = player_country_tier - opponent_country_tier
    p_atk_mod = 1.0 + max(0, diff * 0.02)   # 高 tier 微优势
    o_atk_mod = 1.0 + max(0, -diff * 0.02)
    p_hp_mod  = 1.0
    o_hp_mod  = 1.0

    # 每车道出牌队列（pad 到 NUM_LANES，避免越界）
    p_q = [list(player_lanes[i]) if i < len(player_lanes) else []
           for i in range(NUM_LANES)]
    o_q = [list(opponent_lanes[i]) if i < len(opponent_lanes) else []
           for i in range(NUM_LANES)]

    # 队首卡当前剩余 HP（逐卡击破模型：每张卡独立生命，阵亡则下一张上场）
    p_hp = [round((p_q[i][0].hp if p_q[i] else 0) * p_hp_mod) for i in range(NUM_LANES)]
    o_hp = [round((o_q[i][0].hp if o_q[i] else 0) * o_hp_mod) for i in range(NUM_LANES)]

    lane_winner: list[Optional[str]] = [None] * NUM_LANES
    turns = 0

    while turns < max_turns:
        turns += 1
        any_active = False
        for i in range(NUM_LANES):
            if lane_winner[i] is not None:
                continue

            pc = p_q[i][0] if p_q[i] else None
            oc = o_q[i][0] if o_q[i] else None

            if pc and oc:
                p_base = getattr(pc, '_effective_atk', pc.atk)
                o_base = getattr(oc, '_effective_atk', oc.atk)
                p_eff = round(p_base * p_atk_mod)
                o_eff = round(o_base * o_atk_mod)
                p_hp[i] -= o_eff
                o_hp[i] -= p_eff
                any_active = True
                if p_hp[i] <= 0:
                    p_q[i].pop(0)
                    p_hp[i] = p_q[i][0].hp if p_q[i] else 0
                if o_hp[i] <= 0:
                    o_q[i].pop(0)
                    o_hp[i] = o_q[i][0].hp if o_q[i] else 0
            elif pc and not oc:
                lane_winner[i] = "player"
            elif oc and not pc:
                lane_winner[i] = "opponent"

            # 回合结束判定（队列空 → 该车道分胜负；平局随机判定，消除系统性偏向）
            if not p_q[i] and not o_q[i]:
                if p_hp[i] > o_hp[i]:
                    lane_winner[i] = "player"
                elif o_hp[i] > p_hp[i]:
                    lane_winner[i] = "opponent"
                # else: 双方空车道且 HP=0 → 无卡参与，跳过不算
            elif not p_q[i]:
                lane_winner[i] = "opponent"
            elif not o_q[i]:
                lane_winner[i] = "player"

        if not any_active or all(w is not None for w in lane_winner):
            break

    # 兜底：极少数未决车道按 HP 判定；双方空车道不计数
    for i in range(NUM_LANES):
        if lane_winner[i] is not None:
            continue
        if p_hp[i] == 0 and o_hp[i] == 0:
            # 双方空车道 → 不计入胜负
            continue
        if p_hp[i] > o_hp[i]:
            lane_winner[i] = "player"
        elif o_hp[i] > p_hp[i]:
            lane_winner[i] = "opponent"
        else:
            lane_winner[i] = random.choice(("player", "opponent"))

    player_wins   = sum(1 for w in lane_winner if w == "player")
    opponent_wins = sum(1 for w in lane_winner if w == "opponent")

    if player_wins > opponent_wins:
        winner, win_type = "player", "normal"
    elif opponent_wins > player_wins:
        winner, win_type = "opponent", "normal"
    else:
        if sum(p_hp) > sum(o_hp):
            winner = "player"
        elif sum(o_hp) > sum(p_hp):
            winner = "opponent"
        else:
            winner = random.choice(("player", "opponent"))
        win_type = "hp"

    lane_results = [{
        "lane": i,
        "player_hp": max(0, p_hp[i]), "opp_hp": max(0, o_hp[i]),
        "won": lane_winner[i] == "player",
    } for i in range(NUM_LANES)]

    return BattleResult(
        winner=winner, player_wins=player_wins, opponent_wins=opponent_wins,
        win_type=win_type, lane_results=lane_results,
        player_total_hp=max(0, sum(p_hp)), opponent_total_hp=max(0, sum(o_hp)),
        turns=turns,
    )


def simulate_opponent_deck(
    pool: list,
    country_tier: int = 1,
    seed: int = 999,
) -> list[list]:
    """随机生成对手 5 车道编队（每车道 1-4 张），用于 Demo 对战。"""
    rng = random.Random(seed)
    lanes = []
    for _ in range(NUM_LANES):
        lane_size = rng.randint(1, 4)
        lanes.append(rng.sample(pool, k=min(lane_size, len(pool))))
    return lanes
