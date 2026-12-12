"""
tasks.py — 每日任务系统（对齐 module_02_api.md §7 规格）

- 7 个每日任务，名义总额 190 万/天
- 日领取上限 DAILY_REWARD_CAP = 60 万（无黑元）：
  领取时实付 = min(任务奖励, 剩余当日额度)，额度用尽后领取为 0
"""

from dataclasses import dataclass, field
from typing import Optional

DAILY_REWARD_CAP = 600_000


@dataclass
class Task:
    task_id: str
    description: str
    condition: str
    target: int
    reward: int
    completed: bool = False
    rewarded: bool = False


# 固定 task_id（对齐 module_02_api.md §7.1 daily_tasks_list）
TASKS = [
    Task(task_id="daily_login",            description="登录游戏",              condition="login",           target=1, reward=50_000),
    Task(task_id="daily_play_1",           description="完成1场战斗",           condition="battle_complete", target=1, reward=150_000),
    Task(task_id="daily_play_3",           description="完成3场战斗",           condition="battle_complete", target=3, reward=300_000),
    Task(task_id="daily_win_1",            description="获胜1场",               condition="battle_win",      target=1, reward=300_000),
    Task(task_id="daily_win_3",            description="获胜3场",               condition="battle_win",      target=3, reward=500_000),
    Task(task_id="daily_use_5_countries",  description="在牌组中使用5个不同国家卡牌", condition="country_used",  target=5, reward=100_000),
    Task(task_id="daily_kill_3_nuclear",   description="摧毁3个核打击装置",      condition="nuclear_killed",  target=3, reward=500_000),
]

# 名义总额（未计日上限）：1,900,000
NOMINAL_DAILY_TOTAL = sum(t.reward for t in TASKS)


@dataclass
class TaskState:
    tasks: list[Task] = field(default_factory=list)
    progress: dict[str, int] = field(default_factory=dict)
    claimed_total: int = 0          # 当日已实付奖励累计（用于 60 万上限）


def init_tasks() -> TaskState:
    state = TaskState()
    for t in TASKS:
        task = Task(**t.__dict__)
        state.tasks.append(task)
        state.progress[task.task_id] = 0
    return state


def trigger_event(state: TaskState, event: str, meta: dict) -> TaskState:
    for task in state.tasks:
        if task.completed or task.rewarded:
            continue
        if task.condition == event:
            if task.condition == "country_used":
                cnt = meta.get("country_count", 0)
                state.progress[task.task_id] = max(state.progress[task.task_id], cnt)
            else:
                state.progress[task.task_id] += 1
            if state.progress[task.task_id] >= task.target:
                task.completed = True
    return state


def claim_reward(state: TaskState, task_id: str) -> tuple[TaskState, int]:
    """
    领取任务奖励。返回 (state, 实付金额)。
    实付 = min(任务奖励, 当日剩余额度)；额度用尽 → 0（任务不标记已领，次日可领）。
    """
    task = next((t for t in state.tasks if t.task_id == task_id), None)
    if task is None or not task.completed or task.rewarded:
        return state, 0

    remaining = DAILY_REWARD_CAP - state.claimed_total
    if remaining <= 0:
        return state, 0            # 日上限已满，不消耗任务

    pay = min(task.reward, remaining)
    task.rewarded = True
    state.claimed_total += pay
    return state, pay


def get_total_claimable(state: TaskState) -> int:
    """当前可领取总额（受当日剩余额度约束）。"""
    total = sum(t.reward for t in state.tasks if t.completed and not t.rewarded)
    remaining = max(0, DAILY_REWARD_CAP - state.claimed_total)
    return min(total, remaining)
