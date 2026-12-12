-- M4-A 卡包分级 schema（5 张卡包表 + 1 张余额表 + 1 张幂等订单表）

-- 卡包档位配置
CREATE TABLE IF NOT EXISTS game_pack_tier (
    tier_id         INTEGER PRIMARY KEY,       -- 1..6
    name            TEXT    NOT NULL,
    price_wuhei     INTEGER NOT NULL,          -- 单价（无黑元，万*10000）
    daily_limit     INTEGER NOT NULL,          -- 每日限购
    weekly_limit    INTEGER NOT NULL DEFAULT 0,-- 周限购（0=无）
    guarantee_count INTEGER NOT NULL DEFAULT 0,-- 保底包数（0=无）
    pool_source     TEXT    NOT NULL DEFAULT 'main', -- main / all
    enabled         INTEGER NOT NULL DEFAULT 1
);

-- 卡包级概率配置（整数百分比）
CREATE TABLE IF NOT EXISTS game_pack_probability (
    tier_id     INTEGER NOT NULL,
    card_level  INTEGER NOT NULL,              -- 1..8
    probability INTEGER NOT NULL,              -- 10 = 10%
    PRIMARY KEY (tier_id, card_level)
);

-- 玩家开包记录
CREATE TABLE IF NOT EXISTS game_pack_open_log (
    open_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    tier_id     INTEGER NOT NULL,
    cards_json  TEXT    NOT NULL,
    opened_at   TEXT    NOT NULL DEFAULT (datetime('now','+8 hours'))
);
CREATE INDEX IF NOT EXISTS idx_pack_open_user_time
    ON game_pack_open_log(user_id, opened_at);

-- 玩家每日/每周限购计数
CREATE TABLE IF NOT EXISTS game_pack_purchase (
    user_id     INTEGER NOT NULL,
    tier_id     INTEGER NOT NULL,
    period_type TEXT    NOT NULL,              -- 'daily' / 'weekly'
    period_key  TEXT    NOT NULL,              -- 'YYYY-MM-DD' / 'YYYY-Www'
    count       INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, tier_id, period_type, period_key)
);

-- 玩家保底计数（每档独立）
CREATE TABLE IF NOT EXISTS game_pack_pity (
    user_id       INTEGER NOT NULL,
    tier_id       INTEGER NOT NULL,
    pity_count    INTEGER NOT NULL DEFAULT 0,
    last_pity_at  TEXT,
    PRIMARY KEY (user_id, tier_id)
);

-- 玩家余额（无黑元）—— M4-A 扣款前置依赖
CREATE TABLE IF NOT EXISTS game_user_balance (
    user_id     INTEGER PRIMARY KEY,
    balance     INTEGER NOT NULL DEFAULT 100000000000,  -- 1000 亿
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now','+8 hours'))
);

-- 幂等订单表（同一 order_id 重复提交只处理一次）
CREATE TABLE IF NOT EXISTS game_pack_order (
    order_id    TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL,
    tier_id     INTEGER NOT NULL,
    result_json TEXT    NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now','+8 hours'))
);
