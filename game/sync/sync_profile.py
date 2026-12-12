"""
M2.5 登录同步核心逻辑（游戏端自给自足版）
──────────────────────────────────────────
数据来源优先级（主站为「可选增强」，不再硬依赖）：
  1. 主站 main.db —— 仅当文件存在且可读时使用；任何异常静默降级
  2. 游戏端本地 —— game_user_sync（同步缓存）→ game_local_user（本地注册表）

科技数据全部由游戏端自有数据提供：
  - national_tech ← game/db/data/card_pool.json（seed.NATIONAL_TECH）
  - tech_addons   ← game.db 的 game_tech_addon 表（游戏端自有，默认空）

结论：主站不可用时，登录 / 档案 / 科技 / ATK 倍率链路仍可在本地完整闭环。
"""
import sqlite3, jwt, os
from datetime import datetime, timezone, timedelta
from ..db import get_game_db
from ..db.seed import (
    COUNTRIES, MAIN_COUNTRY_IDS, VASSAL_OF, NATIONAL_TECH,
    TECH_CATEGORIES, GAME_CAT_MAP, EFFECT_TO_COLUMN,
    TECH_ADDONS, FULL_COUNTRY_DATA,
)

class _TokenError(Exception):
    pass

class _UserNotFound(Exception):
    pass

class _NoCountry(Exception):
    pass

SECRET = '2039-first-international-secret-key-32bytes'
SYNC_VERSION = 4

# 本地注册玩家的默认国籍：13 白迁共制共和国（T1），与 demo 既有默认一致
DEFAULT_COUNTRY_ID = 13

MAIN_DB_WIN = (
    'file:C:/Users/xiaob/Desktop/办公/2039_First_International'
    '/database/main.db?mode=ro'
)
MAIN_DB_LINUX = (
    'file:/home/xiaobai123/2039_First_International'
    '/database/main.db?mode=ro'
)

# ── 主站 countries 表缺 alignment → 游戏端补齐映射 ────────────
MAIN_ALIGNMENT_MAP = {cid: d['alignment'] for cid, d in FULL_COUNTRY_DATA.items()}
MAIN_ECONOMY_MAP  = {cid: d['economy']   for cid, d in FULL_COUNTRY_DATA.items()}


# ── 主站连接（可选）────────────────────────────────────────────

def _main_db_uri() -> str:
    return MAIN_DB_LINUX if os.name != 'nt' else MAIN_DB_WIN


def main_station_available() -> bool:
    """主站 main.db 是否可用。不可用不影响游戏运行（自给自足）。"""
    return os.path.exists(_main_db_uri().split('?')[0].replace('file:', ''))


def get_main_conn():
    if not main_station_available():
        raise FileNotFoundError('主站 main.db 不可用（游戏端自给自足模式下可忽略）')
    return sqlite3.connect(_main_db_uri(), uri=True)


# ── 身份：自签 token + 本地注册 ───────────────────────────────

def issue_token(user_id: int, nickname: str, role: str = 'User',
                country_id: int = DEFAULT_COUNTRY_ID) -> str:
    """游戏端自签 JWT（自给自足登录，无需主站签发）"""
    return jwt.encode(
        {'id': user_id, 'nickname': nickname, 'role': role, 'country_id': country_id},
        SECRET, algorithm='HS256',
    )


def verify_token(token: str) -> dict:
    """验证 JWT，返回 {'id', 'nickname', 'role', 'country_id'}"""
    try:
        payload = jwt.decode(token, SECRET, algorithms=['HS256'])
        if 'id' not in payload:
            raise ValueError('Missing id in JWT')
        return payload
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError) as e:
        raise _TokenError(f'Invalid token: {e}')


def register_local_user(user_id: int, user_code: str, nickname: str,
                        country_id: int = DEFAULT_COUNTRY_ID,
                        role: str = 'User',
                        country_status: str = 'Independent') -> None:
    """在游戏端本地注册/更新玩家（自给自足的身份源，替代主站 users 表）"""
    if country_id in (None, 1):
        raise _NoCountry('用户无国籍，禁止进入游戏')
    conn = get_game_db()
    try:
        conn.execute('''
            INSERT OR REPLACE INTO game_local_user(
                user_id, user_code, nickname, role, country_id, country_status,
                created_at
            ) VALUES(?,?,?,?,?,?,datetime('now','+8 hours'))
        ''', (user_id, user_code, nickname, role, country_id, country_status))
        conn.commit()
    finally:
        conn.close()


# ── 科技 / 倍率计算 ──────────────────────────────────────────

def _calc_tier(tech: dict) -> tuple:
    """反算 tier: 12 类最高级 >=6=T1 / >=4=T2 / >=2=T3 / else=T4"""
    if not tech:
        return 4, 0
    max_lv = max((max(v) for v in tech.values()), default=0)
    if max_lv >= 6: return 1, max_lv
    elif max_lv >= 4: return 2, max_lv
    elif max_lv >= 2: return 3, max_lv
    else: return 4, max_lv


def _calc_unlocked_levels(tech: dict) -> dict:
    """12 类 tech → 8 游戏兵种类最大可解锁等级"""
    result = {}
    for src, game_cat in GAME_CAT_MAP.items():
        levels = tech.get(src, [])
        best = max(levels) if levels else 0
        result[game_cat] = max(result.get(game_cat, 0), best)
    return result


def _calc_atk_multipliers(tech_addons: list, country_id: int) -> dict:
    """加法叠加：effect_value 是整数百分比，10=+10%"""
    cols = {k: 0.0 for k in set(EFFECT_TO_COLUMN.values())}
    for a in tech_addons:
        col = EFFECT_TO_COLUMN.get(a['effect_type'], 'general')
        cols[col] += a['effect_value'] / 100.0

    result = {}
    for col, bonus in cols.items():
        result[col] = round(1.0 + bonus, 4)
    # 确保 8 列全
    for col in ['infantry', 'tank', 'naval', 'air', 'missile', 'aa', 'at', 'general']:
        if col not in result:
            result[col] = 1.0
    return result


def _load_local_addons(country_id: int) -> list:
    """从游戏端自有表 game_tech_addon 读取附加科技（自给自足，默认空）"""
    conn = get_game_db()
    try:
        rows = conn.execute('''
            SELECT id, country_id, category, parent_level, addon_idx,
                   name, short_desc, effect_type, effect_value, is_global
            FROM game_tech_addon WHERE country_id=?
            ORDER BY category, parent_level, addon_idx
        ''', (country_id,)).fetchall()
    except sqlite3.OperationalError:
        rows = []
    finally:
        conn.close()
    return [dict(r) for r in rows]


# ── 档案来源：主站（可选）/ 本地（主）────────────────────────

def fetch_main_user(user_id: int) -> dict:
    """【仅主站】从主站 main.db 读用户档案。主站不可用时抛 FileNotFoundError。"""
    conn = get_main_conn()
    conn.row_factory = sqlite3.Row
    try:
        user = conn.execute('''
            SELECT u.id, u.user_code, u.nickname, u.role, u.country_id,
                   u.country_status, c.name AS country_name, c.color_hex
            FROM users u
            LEFT JOIN countries c ON u.country_id = c.id
            WHERE u.id = ?
        ''', (user_id,)).fetchone()

        if not user:
            raise _UserNotFound(f'User {user_id} not found')
        if user['country_id'] == 1 or user['country_id'] is None:
            raise _NoCountry('用户无国籍，禁止进入游戏')

        result = dict(user)
        cid = result['country_id']
        # 补齐 alignment / economy（主站 countries 表无此列）
        result['alignment'] = MAIN_ALIGNMENT_MAP.get(cid, 'neutral')
        result['economy'] = MAIN_ECONOMY_MAP.get(cid, 0)
        return result
    finally:
        conn.close()


def fetch_local_user(user_id: int) -> dict:
    """【仅本地】从 game_user_sync（缓存）→ game_local_user（注册表）读档案。"""
    conn = get_game_db()
    try:
        row = None
        for tbl in ('game_user_sync', 'game_local_user'):
            try:
                row = conn.execute(
                    f'SELECT * FROM {tbl} WHERE user_id=?', (user_id,)
                ).fetchone()
            except sqlite3.OperationalError:
                row = None
            if row is not None:
                break
    finally:
        conn.close()

    if row is None:
        raise _UserNotFound(f'User {user_id} not found in game-side registry')

    d = dict(row)
    cid = d.get('country_id')
    if cid in (None, 1):
        raise _NoCountry('用户无国籍，禁止进入游戏')

    info = COUNTRIES.get(cid, {})
    d['id'] = d.get('user_id')
    d['user_code'] = d.get('user_code') or f'U{user_id}'
    d['nickname'] = d.get('nickname') or d['user_code']
    d['role'] = d.get('role') or 'User'
    d['country_status'] = d.get('country_status') or 'Independent'
    d['country_name'] = d.get('country_name') or info.get('name') or f'国家{cid}'
    d['alignment'] = d.get('alignment') or info.get('alignment') or 'neutral'
    d['color_hex'] = d.get('color_hex') or info.get('color_hex') or '#888888'
    if d.get('country_economy') in (None, 0):
        d['country_economy'] = info.get('economy', MAIN_ECONOMY_MAP.get(cid, 0))
    return d


def fetch_user_profile(user_id: int) -> dict:
    """
    统一档案入口（本地优先，主站可选）：
      1. 主站 main.db 存在 → 尝试读取；失败则静默降级
      2. 游戏端本地注册表 → game_user_sync / game_local_user
    科技数据恒由游戏端自有数据注入（national_tech / tech_addons）。
    """
    base = None
    used = 'game_local'
    if main_station_available():
        try:
            base = fetch_main_user(user_id)
            used = 'main_station'
        except _NoCountry:
            raise          # 主站明确拒绝（无国籍）→ 不降级
        except Exception:
            base = None    # 主站无此用户/读取异常 → 一律降级本地
    if base is None:
        base = fetch_local_user(user_id)   # 本地也没有才抛 _UserNotFound
        used = 'game_local'

    cid = base['country_id']
    base['id'] = base.get('id', base.get('user_id'))
    base['_source'] = used
    base['national_tech'] = NATIONAL_TECH.get(cid, {})
    base['tech_addons'] = _load_local_addons(cid) or list(TECH_ADDONS)
    if base.get('economy') is None:
        base['economy'] = base.get('country_economy') or COUNTRIES.get(cid, {}).get('economy', 0)
    return base


# ── 写入缓存 ─────────────────────────────────────────────────

def write_sync(profile: dict):
    """幂等写入游戏端 cache 表"""
    conn = get_game_db()
    try:
        cid = profile['country_id']
        tech = profile['national_tech']
        addons = profile['tech_addons']
        tier, max_lv = _calc_tier(tech)
        muls = _calc_atk_multipliers(addons, cid)

        # 1. game_user_sync
        conn.execute('''
            INSERT OR REPLACE INTO game_user_sync(
                user_id, user_code, nickname, role, country_id,
                country_name, country_status, alignment, color_hex,
                country_economy, is_main_country, tier, max_level_overall,
                vassal_of, synced_at, sync_version
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,datetime('now','+8 hours'),?)
        ''', (
            profile['id'], profile['user_code'], profile['nickname'],
            profile['role'], cid, profile['country_name'],
            profile['country_status'], profile['alignment'],
            profile['color_hex'], profile.get('economy', 0),
            1 if cid in MAIN_COUNTRY_IDS else 0,
            tier, max_lv,
            VASSAL_OF.get(cid),
            SYNC_VERSION
        ))

        # 2. game_country_tech
        conn.execute('DELETE FROM game_country_tech WHERE country_id=?', (cid,))
        for cat, levels in tech.items():
            for lv in levels:
                conn.execute(
                    'INSERT OR IGNORE INTO game_country_tech(country_id,category,level) VALUES(?,?,?)',
                    (cid, cat, lv)
                )

        # 3. game_tech_addon
        conn.execute('DELETE FROM game_tech_addon WHERE country_id=?', (cid,))
        for a in addons:
            conn.execute('''
                INSERT OR IGNORE INTO game_tech_addon(
                    id,country_id,category,parent_level,addon_idx,
                    name,short_desc,effect_type,effect_value,is_global
                ) VALUES(?,?,?,?,?,?,?,?,?,?)
            ''', (
                a['id'], cid, a['category'], a['parent_level'],
                a['addon_idx'], a['name'], a.get('short_desc'),
                a['effect_type'], a['effect_value'],
                a.get('is_global', 0)
            ))

        # 4. game_atk_multiplier
        conn.execute('''
            INSERT OR REPLACE INTO game_atk_multiplier(
                country_id, infantry, tank, naval, air, missile,
                aa, at, general, synced_at
            ) VALUES(?,?,?,?,?,?,?,?,?,datetime('now','+8 hours'))
        ''', (
            cid,
            muls['infantry'], muls['tank'], muls['naval'],
            muls['air'], muls['missile'], muls['aa'],
            muls['at'], muls['general']
        ))

        conn.commit()
    finally:
        conn.close()


def do_sync(token: str) -> dict:
    """
    完整同步流程（自给自足）：
    1. 验证 JWT（游戏端自签）
    2. 读取玩家档案（本地优先）
    3. 写入游戏端 cache
    4. 返回前端用数据结构
    """
    claims = verify_token(token)
    profile = fetch_user_profile(claims['id'])
    write_sync(profile)

    cid = profile['country_id']
    tech = profile['national_tech']
    addons = profile['tech_addons']
    tier, max_lv = _calc_tier(tech)
    muls = _calc_atk_multipliers(addons, cid)

    return {
        # 顶层便捷字段（demo / 前端直读）
        'country_id': cid,
        'country_name': profile['country_name'],
        'tier': tier,
        'max_level_overall': max_lv,
        'source': profile.get('_source', 'game_local'),
        'user': {
            'id': profile['id'],
            'user_code': profile['user_code'],
            'nickname': profile['nickname'],
            'role': profile['role'],
        },
        'country': {
            'id': cid,
            'name': profile['country_name'],
            'alignment': profile['alignment'],
            'color_hex': profile['color_hex'],
            'economy': profile.get('economy', 0),
            'tier': tier,
            'max_level_overall': max_lv,
            'is_main_country': cid in MAIN_COUNTRY_IDS,
            'vassal_of': VASSAL_OF.get(cid),
        },
        'national_tech': tech,
        'tech_addons': addons,
        'atk_multipliers': muls,
        'unlocked_card_levels': _calc_unlocked_levels(tech),
        'synced_at': datetime.now(timezone(timedelta(hours=8))).isoformat(),
        'sync_version': SYNC_VERSION,
    }
