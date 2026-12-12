"""
M2.5 Flask 蓝图：/api/game/sync
"""
from flask import Blueprint, request, jsonify
from .sync_profile import do_sync, _TokenError, _UserNotFound, _NoCountry

sync_bp = Blueprint('game_sync', __name__, url_prefix='/api/game')


@sync_bp.post('/sync')
def sync_profile():
    """
    前端登录后调用
    Body: { "token": "<主站 JWT>" }
    """
    data = request.get_json(silent=True) or {}
    token = (data.get('token', '') or '').strip()
    if not token:
        return jsonify({'error': 'Missing token'}), 400

    try:
        result = do_sync(token)
        return jsonify(result)
    except _TokenError as e:
        return jsonify({'error': str(e)}), 401
    except _NoCountry as e:
        return jsonify({'error': str(e)}), 403
    except _UserNotFound as e:
        return jsonify({'error': str(e)}), 404


@sync_bp.get('/sync/status')
def sync_status():
    """查当前 session 的同步状态（前端轮询用）"""
    # 后续接 session 管理后实现
    return jsonify({'status': 'ok', 'note': 'session not implemented yet'})
