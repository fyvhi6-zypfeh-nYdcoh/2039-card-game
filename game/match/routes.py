"""M3-D 匹配/段位/排行榜 Flask 蓝图"""
from flask import Blueprint, request, jsonify, session, g
from .matcher import enter_queue, poll_match, PermissionError
from .rank import apply_match_result, get_leaderboard

match_bp = Blueprint('m3_match', __name__, url_prefix='/api/match')


def _uid():
    """从 session 取 user_id——与 M1 app.py 共享 session"""
    uid = session.get('user_id') if session else None
    if not uid:
        # 尝试 JWT header
        auth = request.headers.get('Authorization', '')
        if auth.startswith('Bearer '):
            import jwt
            try:
                payload = jwt.decode(auth[7:], '2039-first-international-secret-key-32bytes',
                                     algorithms=['HS256'])
                uid = payload.get('id')
            except Exception:
                pass
    if not uid:
        return None
    return int(uid)


@match_bp.post('/enter_queue')
def api_enter_queue():
    user_id = _uid()
    if not user_id:
        return jsonify({'error': 'Not logged in'}), 401
    try:
        result = enter_queue(user_id)
        if result.get('status') == 'queued':
            return jsonify(result), 200
        return jsonify({'error': 'You are already in queue'}), 409
    except PermissionError as e:
        return jsonify({'error': str(e)}), 403


@match_bp.get('/poll')
def api_poll():
    user_id = _uid()
    if not user_id:
        return jsonify({'error': 'Not logged in'}), 401
    result = poll_match(user_id)
    return jsonify(result), 200


@match_bp.post('/result')
def api_result():
    user_id = _uid()
    if not user_id:
        return jsonify({'error': 'Not logged in'}), 401
    data = request.get_json(silent=True) or {}
    match_id = data.get('match_id')
    winner   = data.get('winner_side')      # 'A'/'B'/None
    my_side  = data.get('my_side')          # 'A'/'B'
    surrender = data.get('surrender', False)

    if not match_id or my_side not in ('A', 'B'):
        return jsonify({'error': 'Missing match_id or my_side'}), 400

    # 写 ended_at
    from ..db import get_game_db
    conn = get_game_db()
    try:
        conn.execute('''
            UPDATE game_match_record
            SET winner_side=?, duration_turns=?, ended_at=datetime('now','+8 hours'),
                surrender_a=?, surrender_b=?
            WHERE match_id=?
        ''', (
            winner,
            data.get('duration_turns'),
            1 if (surrender and my_side == 'A') else 0,
            1 if (surrender and my_side == 'B') else 0,
            match_id,
        ))
        conn.commit()
    finally:
        conn.close()

    result = apply_match_result(user_id, winner, my_side, surrender)
    return jsonify({
        'your_new_rank': {
            'tier':  result['new_tier'],
            'score': result['new_score'],
            'delta': result['delta'],
        },
        'rank_up':      result['rank_up'],
        'reward_wuhei': result['reward_wuhei'],
    }), 200


@match_bp.get('/leaderboard')
def api_leaderboard():
    alignment = request.args.get('alignment', '')
    limit     = request.args.get('limit', 50, type=int)
    rows = get_leaderboard(alignment, limit)
    return jsonify([dict(r) for r in rows]), 200
