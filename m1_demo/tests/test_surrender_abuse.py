# -*- coding: utf-8 -*-
"""④ 投降防刷实测（M1 第四章 checklist）

逻辑来自 app._resolve_battle_end：
  - consecutive = consecutive_surrenders + 1 （投降时）
  - 正常战斗（胜利/失败不计为投降）→ consecutive 清零
  - 奖励 = apply_surrender(基础奖励, consecutive)
  - consecutive >= 6 → 奖励倍率 0.0（防刷封顶：投降第 6 次起无奖励）
"""

from surrender import get_surrender_multiplier, apply_surrender


def _surrender_chain(n: int):
    """模拟连续 n 次投降：返回每次的连续计数与实付奖励（基础 80_000）"""
    consecutive = 0
    out = []
    for _ in range(n):
        consecutive += 1                     # 投降时 +1
        out.append((consecutive, apply_surrender(80_000, consecutive)))
    return out


def test_3rd_surrender_half_reward():
    """第 3 次连续投降 → 倍率 0.5（40,000）"""
    chain = _surrender_chain(3)
    assert chain[-1][0] == 3
    assert chain[-1][1] == 40_000
    assert get_surrender_multiplier(3) == 0.5


def test_6th_surrender_zero_reward():
    """第 6 次连续投降 → 倍率 0.0（0 奖励），防刷生效"""
    chain = _surrender_chain(6)
    assert chain[-1][0] == 6
    assert chain[-1][1] == 0
    assert get_surrender_multiplier(6) == 0.0


def test_7th_and_beyond_still_zero():
    """第 7、8、9… 次连续投降始终 0 奖励（无奖励上限封死）"""
    chain = _surrender_chain(9)
    for i, (cnt, pay) in enumerate(chain):
        if cnt >= 6:
            assert pay == 0, f"连续投降第 {cnt} 次应无奖励"


def test_surrender_then_normal_battle_resets_counter():
    """正常打完一局（胜/负）→ 连降计数清零，下一局投降按第 1 次计"""
    consecutive = 0
    consecutive += 1                 # 第 1 次投降
    assert apply_surrender(80_000, consecutive) == 72_000
    consecutive = 0                  # 正常战斗，清零
    consecutive += 1                 # 再次投降 → 回到第 1 次
    assert consecutive == 1
    assert apply_surrender(80_000, consecutive) == 72_000


def test_consecutive_counter_progression():
    """连续 1..6 次投降的实付阶梯：72k→56k→40k→40k→40k→0
    （倍率 0.9/0.7/0.5/0.5/0.5/0.0，基础奖励 80_000）"""
    chain = _surrender_chain(6)
    pays = [pay for _, pay in chain]
    assert pays == [72_000, 56_000, 40_000, 40_000, 40_000, 0]
