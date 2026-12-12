# -*- coding: utf-8 -*-
"""M4-A 卡包 Flask 蓝图：/api/pack/*"""
from flask import Blueprint, request, jsonify, session, g

from .pack_config import PACK_TIERS, VALID_TIER_IDS
from .pack_opener import open_pack, get_history, PackLimitError

pack_bp = Blueprint('m4a_pack', __name__, url_prefix='/api/pack')


def _uid():
    """从 session 或 Bearer JWT 取 user_id（与 M3-D 一致）"""
    uid = session.get('user_id') if session else None
    if not uid:
        auth = request.headers.get('Authorization', '')
        if auth.startswith('Bearer '):
            import jwt
            try:
                payload = jwt.decode(
                    auth[7:], '2039-first-international-secret-key-32bytes',
                    algorithms=['HS256'])
                uid = payload.get('id')
            except Exception:
                pass
    return int(uid) if uid else None


def _user_country_id(uid: int) -> int:
    from ..db import get_game_db
    conn = get_game_db()
    try:
        row = conn.execute(
            "SELECT country_id FROM game_user_sync WHERE user_id=?", (uid,)
        ).fetchone()
        if not row or not row['country_id']:
            raise PackLimitError('用户未同步或无国籍', 403)
        return row['country_id']
    finally:
        conn.close()


@pack_bp.get('/tiers')
def api_tiers():
    return jsonify([
        dict(t) for t in PACK_TIERS
    ])


@pack_bp.post('/buy')
def api_buy():
    uid = _uid()
    if not uid:
        return jsonify({'error': 'Not logged in'}), 401
    data = request.get_json(silent=True) or {}
    tier_id = data.get('tier_id')
    if tier_id not in VALID_TIER_IDS:
        return jsonify({'error': 'Invalid tier_id'}), 400
    order_id = data.get('order_id')

    try:
        country_id = _user_country_id(uid)
        result = open_pack(uid, tier_id, country_id, order_id=order_id)
        return jsonify(result), 200
    except PackLimitError as e:
        return jsonify({'error': str(e)}), e.status
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@pack_bp.get('/history')
def api_history():
    uid = _uid()
    if not uid:
        return jsonify({'error': 'Not logged in'}), 401
    limit = request.args.get('limit', 20, type=int)
    return jsonify(get_history(uid, limit))
