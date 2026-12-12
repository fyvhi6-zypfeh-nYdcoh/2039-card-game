"""tests/test_tasks.py"""
from tasks import init_tasks, trigger_event, claim_reward, get_total_claimable, TASKS, DAILY_REWARD_CAP


def test_init_tasks():
    state = init_tasks()
    assert len(state.tasks) == 7
    assert all(not t.completed for t in state.tasks)
    assert all(not t.rewarded  for t in state.tasks)
    # task_ids 唯一
    ids = [t.task_id for t in state.tasks]
    assert len(ids) == len(set(ids))


def test_login_task():
    state = init_tasks()
    state = trigger_event(state, "login", {})
    t = next(t for t in state.tasks if t.task_id == "daily_login")
    assert t.completed
    assert not t.rewarded


def test_battle_win_task():
    state = init_tasks()
    state = trigger_event(state, "battle_win", {})
    t = next(t for t in state.tasks if t.task_id == "daily_win_1")
    assert t.completed


def test_battle_complete_task_3():
    """battle_complete 需触发 3 次才完成"""
    state = init_tasks()
    t = next(t for t in state.tasks if t.task_id == "daily_play_3")
    for i in range(3):
        state = trigger_event(state, "battle_complete", {})
        assert t.completed == (i >= 2), f"iteration {i}: expected completed={i >= 2}"


def test_reward_cap():
    """全部触发后总奖励不超过每日上限（60 万）"""
    state = init_tasks()
    for ev, meta in [
        ("login",           {}),
        ("battle_complete", {}),
        ("battle_win",      {}),
        ("country_used",    {"country_count": 5}),
        ("nuclear_killed",  {}),
    ]:
        state = trigger_event(state, ev, meta)
        for _ in range(2):
            pass
    # 多触发以覆盖目标次数
    for ev, meta in [
        ("battle_complete", {}),
        ("battle_complete", {}),
        ("battle_win",      {}),
        ("battle_win",      {}),
        ("nuclear_killed",  {}),
        ("nuclear_killed",  {}),
    ]:
        state = trigger_event(state, ev, meta)
    total = get_total_claimable(state)
    assert total <= DAILY_REWARD_CAP


def test_claim_reward():
    state = init_tasks()
    state = trigger_event(state, "login", {})
    state, amt = claim_reward(state, "daily_login")
    assert amt == 50_000
    t = next(t for t in state.tasks if t.task_id == "daily_login")
    assert t.rewarded


def test_claim_same_twice():
    """同一任务不能重复领取"""
    state = init_tasks()
    state = trigger_event(state, "login", {})
    _, amt1 = claim_reward(state, "daily_login")
    _, amt2 = claim_reward(state, "daily_login")
    assert amt1 == 50_000
    assert amt2 == 0   # 第二次无效


def test_claim_incomplete():
    """未完成的任务不能领取"""
    state = init_tasks()
    _, amt = claim_reward(state, "daily_login")
    assert amt == 0


def test_country_used_task():
    """使用 5 个国家完成任务"""
    state = init_tasks()
    t = next(t for t in state.tasks if t.task_id == "daily_use_5_countries")
    assert t.target == 5
    # country_count 3 → 不完成
    state = trigger_event(state, "country_used", {"country_count": 3})
    assert not t.completed
    # country_count 5 → 完成
    state = trigger_event(state, "country_used", {"country_count": 5})
    assert t.completed
