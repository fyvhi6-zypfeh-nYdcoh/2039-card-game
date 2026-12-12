-- M3-D 跨阵营匹配 / 段位 / 排行榜
-- 依赖: game_user_sync (M2.5 已有 alignment)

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
CREATE INDEX IF NOT EXISTS idx_match_queue_score  ON game_match_queue(rank_score);
CREATE INDEX IF NOT EXISTS idx_match_queue_align  ON game_match_queue(alignment);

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
