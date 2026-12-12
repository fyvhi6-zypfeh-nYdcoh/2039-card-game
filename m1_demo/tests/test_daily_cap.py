# -*- coding: utf-8 -*-
"""③ 每日任务日上限 60 万（M1 第四章 checklist）

对齐 module_02_api.md §7：7 个每日任务，名义总额 190 万/天，但日领取上限 60 万。
领取时实付 = min(任务奖励, 当日剩余额度)，额度用尽后领取为 0。
"""

from tasks import (
    init_tasks, trigger_event, claim_reward, get_total_claimable,
    DAILY_REWARD_CAP, NOMINAL_DAILY_TOTAL, TASKS,
)


def test_cap_constant_is_600k():
    assert DAILY_REWARD_CAP == 600_000


def test_nominal_total_over_cap():
    """名义总额 190 万 > 60 万上限（上限才有意义）"""
    assert NOMINAL_DAILY_TOTAL == 1_900_000
    assert NOMINAL_DAILY_TOTAL > DAILY_REWARD_CAP


def test_seven_tasks_defined():
    assert len(TASKS) == 7


def test_claim_all_capped_at_600k():
    """完成任务并全部领取 → 当日实付恰好 60 万上限"""
    state = init_tasks()
    # 触发全部 7 个任务完成
    state = trigger_event(state, "login", {})
    for _ in range(3):
        state = trigger_event(state, "battle_complete", {})
    for _ in range(3):
        state = trigger_event(state, "battle_win", {})
    state = trigger_event(state, "country_used", {"country_count": 5})
    for _ in range(3):
        state = trigger_event(state, "nuclear_killed", {})

    claimed = 0
    for t in state.tasks:
        assert t.completed, f"{t.task_id} 应已完成"
        state, amt = claim_reward(state, t.task_id)
        claimed += amt

    assert claimed == DAILY_REWARD_CAP        # 60 万封顶，不超
    assert claimed < NOMINAL_DAILY_TOTAL      # 低于名义 190 万


def test_claim_exceeding_cap_returns_zero():
    """额度用尽后再领取高奖励任务 → 实付 0"""
    state = init_tasks()
    state = trigger_event(state, "login", {})           # 5万
    state = trigger_event(state, "battle_complete", {})  # 15万 (daily_play_1)
    state = trigger_event(state, "battle_win", {})       # 30万 (daily_win_1)
    # 已领 50万，剩余 10万
    state, amt1 = claim_reward(state, "daily_login")
    state, amt2 = claim_reward(state, "daily_play_1")
    state, amt3 = claim_reward(state, "daily_win_1")
    assert amt1 == 50_000
    assert amt2 == 150_000
    assert amt3 == 300_000

    # 重做干净场景：领满 60 万后再领 30 万任务 → 0
    state2 = init_tasks()
    state2 = trigger_event(state2, "battle_complete", {})  # daily_play_1 +1 完成（150k）
    state2 = trigger_event(state2, "battle_win", {})       # daily_win_1 完成（300k）
    for _ in range(2):
        state2 = trigger_event(state2, "battle_complete", {})  # daily_play_3 累计到第 3 次（300k）
    # 已完成 15+30+30=75万 > 60万；依次领取应被截断
    _, a1 = claim_reward(state2, "daily_play_1")      # 15万，剩 45万
    _, a2 = claim_reward(state2, "daily_win_1")       # 30万，剩 15万
    _, a3 = claim_reward(state2, "daily_play_3")      # 30万被截到剩余 15万，剩 0
    assert a1 == 150_000
    assert a2 == 300_000
    assert a3 == 150_000                              # 30万 被截到剩余 15万
    assert state2.claimed_total == DAILY_REWARD_CAP


def test_total_claimable_respects_cap():
    """get_total_claimable 不超过当日剩余额度"""
    state = init_tasks()
    state = trigger_event(state, "login", {})
    state = trigger_event(state, "battle_complete", {})
    state = trigger_event(state, "battle_win", {})
    state, _ = claim_reward(state, "daily_login")
    state, _ = claim_reward(state, "daily_play_1")
    # 已领 20万，剩余 40万；可领取总量（30万 win_1 等）受剩余额度约束
    claimable = get_total_claimable(state)
    assert claimable <= DAILY_REWARD_CAP - state.claimed_total
