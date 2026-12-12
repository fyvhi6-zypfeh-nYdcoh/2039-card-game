"""M3-D 段位结算 / 升段 / 跨级降段保护"""
from ..db import get_game_db

RANK_TIERS = [
    (1, '新兵',    0,   999),
    (2, '士官', 1000, 1199),
    (3, '尉官', 1200, 1399),
    (4, '校官', 1400, 1599),
    (5, '将官', 1600, 1799),
    (6, '大将', 1800, 99999),
]

WIN_DELTA       =  30
LOSS_DELTA      = -15
SURRENDER_DELTA = -25
STREAK_BONUS_MAX = 20       # 3连胜起 +5/场，最多+20
DECLINE_FLOOR    = 1200     # 1800+ 掉段不出这数
REWARD_BY_TIER   = {2: 200_000, 3: 300_000, 4: 500_000, 5: 800_000, 6: 1_200_000}


def tier_for_score(score: int) -> tuple[int, str]:
    for t, name, lo, hi in RANK_TIERS:
        if lo <= score <= hi:
            return t, name
    return 6, '大将'


def calc_delta(streak: int, is_win: bool, is_surrender: bool = False) -> int:
    if is_surrender:
        return SURRENDER_DELTA
    if is_win:
        bonus = 0
        if streak >= 3:
            bonus = min((streak - 2) * 5, STREAK_BONUS_MAX)
        return WIN_DELTA + bonus
    return LOSS_DELTA


def apply_match_result(user_id: int, winner_side: str | None,
                       my_side: str, surrender: bool = False) -> dict:
    conn = get_game_db()
    try:
        row = conn.execute(
            'SELECT * FROM game_user_rank WHERE user_id=?', (user_id,)
        ).fetchone()
        rank = dict(row) if row else {
            'rank_score': 1000, 'rank_tier': 1, 'streak': 0,
            'wins': 0, 'losses': 0, 'surrenders': 0,
        }

        is_win      = (winner_side == my_side) if winner_side else False
        is_loss     = (winner_side and winner_side != my_side)
        is_surrender = surrender

        if is_win:
            new_streak = max(rank['streak'], 0) + 1
        elif is_loss or is_surrender:
            new_streak = min(rank['streak'], 0) - 1
        else:
            new_streak = rank['streak']

        delta = calc_delta(new_streak, is_win, is_surrender)
        new_score = max(0, rank['rank_score'] + delta)

        # 跨级降段保护
        if rank['rank_score'] >= 1800 and new_score < DECLINE_FLOOR and not is_surrender:
            new_score = DECLINE_FLOOR

        new_tier, _ = tier_for_score(new_score)

        wins_add = 1 if is_win else 0
        loss_add = 1 if is_loss else 0
        surr_add = 1 if is_surrender else 0

        conn.execute('''
            INSERT OR REPLACE INTO game_user_rank(
                user_id, rank_tier, rank_score, wins, losses, surrenders,
                streak, updated_at
            ) VALUES(?,?,?,?,?,?,?,datetime('now','+8 hours'))
        ''', (
            user_id, new_tier, new_score,
            rank['wins'] + wins_add,
            rank['losses'] + loss_add,
            rank['surrenders'] + surr_add,
            new_streak,
        ))
        conn.commit()

        rank_up    = new_tier > rank['rank_tier']
        reward     = REWARD_BY_TIER.get(new_tier, 0) if rank_up else 0

        return {
            'new_score': new_score,
            'new_tier':  new_tier,
            'delta':     delta,
            'rank_up':   rank_up,
            'streak':    new_streak,
            'reward_wuhei': reward,
        }
    finally:
        conn.close()


def get_leaderboard(alignment: str = '', limit: int = 50) -> list[dict]:
    conn = get_game_db()
    try:
        if alignment:
            rows = conn.execute('''
                SELECT * FROM game_leaderboard WHERE alignment=?
                ORDER BY rank_score DESC, wins DESC LIMIT ?
            ''', (alignment, limit)).fetchall()
        else:
            rows = conn.execute('''
                SELECT * FROM game_leaderboard
                ORDER BY rank_score DESC, wins DESC LIMIT ?
            ''', (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
