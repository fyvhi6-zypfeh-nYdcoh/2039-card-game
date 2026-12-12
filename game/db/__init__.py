"""M2.5 游戏端数据库初始化 / 连接管理"""
import sqlite3, os

HERE = os.path.dirname(os.path.abspath(__file__))
GAME_DB = os.path.join(HERE, 'game.db')


def get_game_db(readonly=False):
    """返回游戏端 SQLite 连接（row_factory=Row）"""
    uri = f'file:{GAME_DB}'
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """幂等建表 + seed 写入"""
    conn = get_game_db()
    conn.executescript(_SCHEMA + _M3_SCHEMA)
    # M4-A 卡包分级 schema（独立 .sql，保持模块内聚）
    _m4a_sql = os.path.join(HERE, 'm4a_packs.sql')
    if os.path.exists(_m4a_sql):
        with open(_m4a_sql, 'r', encoding='utf-8') as f:
            conn.executescript(f.read())
    conn.commit()
    conn.close()
    _seed_db()


_SCHEMA = """
CREATE TABLE IF NOT EXISTS game_user_sync (
    user_id             INTEGER PRIMARY KEY,
    user_code           TEXT    NOT NULL,
    nickname            TEXT    NOT NULL,
    role                TEXT    NOT NULL DEFAULT 'User',
    country_id          INTEGER NOT NULL,
    country_name        TEXT    NOT NULL,
    country_status      TEXT    NOT NULL,
    alignment           TEXT    NOT NULL,
    color_hex           TEXT    NOT NULL,
    country_economy     INTEGER NOT NULL DEFAULT 0,
    is_main_country     INTEGER NOT NULL DEFAULT 0,
    tier                INTEGER NOT NULL DEFAULT 4,
    max_level_overall   INTEGER NOT NULL DEFAULT 0,
    vassal_of           INTEGER,
    synced_at           TEXT    NOT NULL DEFAULT (datetime('now','+8 hours')),
    sync_version        INTEGER NOT NULL DEFAULT 3
);

CREATE TABLE IF NOT EXISTS game_country_tech (
    country_id  INTEGER NOT NULL,
    category    TEXT    NOT NULL,
    level       INTEGER NOT NULL,
    PRIMARY KEY (country_id, category, level)
);

-- M2.5 自给自足：游戏端本地玩家注册表（替代主站 users 表）
CREATE TABLE IF NOT EXISTS game_local_user (
    user_id         INTEGER PRIMARY KEY,
    user_code       TEXT    NOT NULL,
    nickname        TEXT    NOT NULL,
    role            TEXT    NOT NULL DEFAULT 'User',
    country_id      INTEGER NOT NULL,
    country_status  TEXT    NOT NULL DEFAULT 'Independent',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now','+8 hours'))
);

CREATE TABLE IF NOT EXISTS game_tech_addon (
    id              INTEGER PRIMARY KEY,
    country_id      INTEGER NOT NULL,
    category        TEXT    NOT NULL,
    parent_level    INTEGER NOT NULL,
    addon_idx       INTEGER NOT NULL,
    name            TEXT    NOT NULL,
    short_desc      TEXT,
    effect_type     TEXT    NOT NULL,
    effect_value    INTEGER NOT NULL,
    is_global       INTEGER NOT NULL DEFAULT 0,
    UNIQUE(country_id, category, parent_level, addon_idx)
);
CREATE INDEX IF NOT EXISTS idx_addon_country_cat ON game_tech_addon(country_id, category);

CREATE TABLE IF NOT EXISTS game_atk_multiplier (
    country_id  INTEGER PRIMARY KEY,
    infantry    REAL    NOT NULL DEFAULT 1.0,
    tank        REAL    NOT NULL DEFAULT 1.0,
    naval       REAL    NOT NULL DEFAULT 1.0,
    air         REAL    NOT NULL DEFAULT 1.0,
    missile     REAL    NOT NULL DEFAULT 1.0,
    aa          REAL    NOT NULL DEFAULT 1.0,
    at          REAL    NOT NULL DEFAULT 1.0,
    general     REAL    NOT NULL DEFAULT 1.0,
    synced_at   TEXT    NOT NULL
);
"""

_M3_SCHEMA = """
CREATE TABLE IF NOT EXISTS game_user_rank (
    user_id     INTEGER PRIMARY KEY,
    rank_tier   INTEGER NOT NULL DEFAULT 1,
    rank_score  INTEGER NOT NULL DEFAULT 1000,
    wins        INTEGER NOT NULL DEFAULT 0,
    losses      INTEGER NOT NULL DEFAULT 0,
    surrenders  INTEGER NOT NULL DEFAULT 0,
    streak      INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now','+8 hours')),
    FOREIGN KEY (user_id) REFERENCES game_user_sync(user_id)
);

CREATE TABLE IF NOT EXISTS game_match_queue (
    user_id     INTEGER PRIMARY KEY,
    enqueued_at TEXT    NOT NULL DEFAULT (datetime('now','+8 hours')),
    rank_score  INTEGER NOT NULL,
    alignment   TEXT    NOT NULL,
    is_bot      INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_match_queue_score ON game_match_queue(rank_score);
CREATE INDEX IF NOT EXISTS idx_match_queue_align ON game_match_queue(alignment);

CREATE TABLE IF NOT EXISTS game_match_record (
    match_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    player_a      INTEGER NOT NULL,
    player_b      INTEGER NOT NULL,
    alignment_a   TEXT    NOT NULL,
    alignment_b   TEXT    NOT NULL,
    winner_side   TEXT,
    duration_turns INTEGER,
    started_at    TEXT    NOT NULL DEFAULT (datetime('now','+8 hours')),
    ended_at      TEXT,
    surrender_a   INTEGER NOT NULL DEFAULT 0,
    surrender_b   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_match_record_player_a ON game_match_record(player_a);
CREATE INDEX IF NOT EXISTS idx_match_record_player_b ON game_match_record(player_b);

DROP VIEW IF EXISTS game_leaderboard;
CREATE VIEW game_leaderboard AS
    SELECT
        us.nickname, us.country_name, us.alignment, us.color_hex,
        rk.rank_tier, rk.rank_score, rk.wins, rk.losses, rk.surrenders,
        ROUND(CAST(rk.wins AS REAL) / NULLIF(rk.wins + rk.losses, 0), 3) AS win_rate
    FROM game_user_rank rk
    JOIN game_user_sync us ON us.user_id = rk.user_id
    WHERE us.country_id != 1
    ORDER BY rk.rank_score DESC, rk.wins DESC;
"""


def _seed_db():
    """写入 24 国 national_tech + tier + multiplier baseline"""
    from .seed import NATIONAL_TECH, COUNTRIES, MAIN_COUNTRY_IDS, VASSAL_OF
    conn = get_game_db()

    # 游戏端 DB 不存 countries 基础信息（读主站）,
    # 但 game_country_tech 用于战斗时查卡池解锁上限
    for cid, tech in NATIONAL_TECH.items():
        for cat, levels in tech.items():
            for lv in levels:
                conn.execute(
                    'INSERT OR IGNORE INTO game_country_tech(country_id,category,level) VALUES(?,?,?)',
                    (cid, cat, lv)
                )

    # 24 国 baseline 倍率 = 1.0（无附加科技时）
    for cid in COUNTRIES:
        conn.execute('''
            INSERT OR IGNORE INTO game_atk_multiplier(
                country_id, infantry, tank, naval, air, missile,
                aa, at, general, synced_at
            ) VALUES(?,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,datetime('now','+8 hours'))
        ''', (cid,))

    conn.commit()
    conn.close()
