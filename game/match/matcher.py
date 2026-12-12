"""
M3-D 跨阵营匹配核心
优先级：同阵营+段位差≤200 > 同阵营+段位差≤500 > 跨阵营（中立 only）> 机器人
"""
import sqlite3
from datetime import datetime, timezone, timedelta
from ..db import get_game_db

RANK_DIFF_INITIAL = 200
RANK_DIFF_RELAXED  = 500
QUEUE_TIMEOUT_S    = 30
TZ_SHANGHAI        = timezone(timedelta(hours=8))

# 中立跨阵营概率折扣（configurable）
CROSS_ALIGNMENT_DISCOUNTS = {
    'neutral': {'covenant': 1.0, 'alliance': 0.5},
}


def get_user_match_state(user_id: int) -> dict:
    conn = get_game_db()
    row = conn.execute('''
        SELECT us.user_id, us.alignment, us.country_id,
               rk.rank_score, rk.rank_tier
        FROM game_user_sync us
        LEFT JOIN game_user_rank rk ON us.user_id = rk.user_id
        WHERE us.user_id = ?
    ''', (user_id,)).fetchone()
    conn.close()
    if not row:
        raise PermissionError('用户未同步')
    return dict(row)


def ensure_rank(user_id: int) -> dict:
    """幂等初始化 game_user_rank 行"""
    conn = get_game_db()
    conn.execute('''
        INSERT OR IGNORE INTO game_user_rank(user_id)
        VALUES(?)
    ''', (user_id,))
    conn.commit()
    row = conn.execute(
        'SELECT * FROM game_user_rank WHERE user_id=?', (user_id,)
    ).fetchone()
    conn.close()
    return dict(row)


def find_opponent(user_id: int, alignment: str, my_score: int,
                  rank_diff: int) -> int | None:
    conn = get_game_db()
    try:
        row = conn.execute('''
            SELECT q.user_id FROM game_match_queue q
            WHERE q.user_id != ?
              AND q.alignment = ?
              AND ABS(q.rank_score - ?) <= ?
            ORDER BY ABS(q.rank_score - ?) ASC
            LIMIT 1
        ''', (user_id, alignment, my_score, rank_diff, my_score)).fetchone()
        return row['user_id'] if row else None
    finally:
        conn.close()


def find_cross_alignment(user_id: int, targets: list[str], my_score: int,
                         rank_diff: int) -> int | None:
    conn = get_game_db()
    try:
        placeholders = ','.join('?' * len(targets))
        row = conn.execute(f'''
            SELECT q.user_id FROM game_match_queue q
            WHERE q.user_id != ?
              AND q.alignment IN ({placeholders})
              AND ABS(q.rank_score - ?) <= ?
            ORDER BY ABS(q.rank_score - ?) ASC
            LIMIT 1
        ''', (user_id, *targets, my_score, rank_diff, my_score)).fetchone()
        return row['user_id'] if row else None
    finally:
        conn.close()


def enter_queue(user_id: int) -> dict:
    ensure_rank(user_id)
    state = get_user_match_state(user_id)
    if state['country_id'] == 1:
        raise PermissionError('无国籍玩家无法匹配')
    conn = get_game_db()
    try:
        existing = conn.execute(
            'SELECT user_id FROM game_match_queue WHERE user_id=?',
            (user_id,)
        ).fetchone()
        if existing:
            return {'status': 'queued', 'queue_size': _queue_size(conn),
                    'estimated_wait_s': 8}
        conn.execute('''
            INSERT INTO game_match_queue(user_id, rank_score, alignment)
            VALUES(?,?,?)
        ''', (user_id, state['rank_score'], state['alignment']))
        conn.commit()
        return {'status': 'queued', 'queue_size': _queue_size(conn),
                'estimated_wait_s': 8}
    finally:
        conn.close()


def poll_match(user_id: int) -> dict:
    conn = get_game_db()
    try:
        me = conn.execute('''
            SELECT rank_score, alignment, enqueued_at FROM game_match_queue
            WHERE user_id=?
        ''', (user_id,)).fetchone()
        if not me:
            return {'status': 'not_in_queue'}
        me = dict(me)
        enqueued = datetime.fromisoformat(me['enqueued_at']).replace(tzinfo=TZ_SHANGHAI)
        elapsed_s = (datetime.now(TZ_SHANGHAI) - enqueued).total_seconds()

        # 1: 同阵营 ±200
        opp = find_opponent(user_id, me['alignment'], me['rank_score'], RANK_DIFF_INITIAL)
        if opp:
            return _finalize_match(conn, user_id, opp, me['alignment'], me['alignment'])

        # 2: 超时后同阵营 ±500
        if elapsed_s >= QUEUE_TIMEOUT_S:
            opp = find_opponent(user_id, me['alignment'], me['rank_score'], RANK_DIFF_RELAXED)
            if opp:
                return _finalize_match(conn, user_id, opp, me['alignment'], me['alignment'])

            # 3: 中立跨阵营兜底
            if me['alignment'] == 'neutral':
                discounts = CROSS_ALIGNMENT_DISCOUNTS.get('neutral', {})
                for target, _ in discounts.items():
                    opp = find_cross_alignment(user_id, [target], me['rank_score'],
                                               RANK_DIFF_RELAXED)
                    if opp:
                        return _finalize_match(conn, user_id, opp,
                                               me['alignment'], target)

        queue_size = conn.execute(
            'SELECT COUNT(*) AS c FROM game_match_queue'
        ).fetchone()['c']
        return {'status': 'searching', 'queue_size': queue_size,
                'elapsed_s': int(elapsed_s)}
    finally:
        conn.close()


def _finalize_match(conn, a_id: int, b_id: int,
                    align_a: str, align_b: str) -> dict:
    cur = conn.execute('''
        INSERT INTO game_match_record(player_a, player_b, alignment_a, alignment_b)
        VALUES(?,?,?,?)
    ''', (a_id, b_id, align_a, align_b))
    match_id = cur.lastrowid
    conn.execute('DELETE FROM game_match_queue WHERE user_id IN (?,?)',
                 (a_id, b_id))
    conn.commit()
    return {
        'status': 'matched',
        'match_id': match_id,
        'opponent_user_id': b_id,
        'alignment_a': align_a,
        'alignment_b': align_b,
    }


def _queue_size(conn) -> int:
    return conn.execute('SELECT COUNT(*) AS c FROM game_match_queue').fetchone()['c']


class PermissionError(Exception):
    pass
