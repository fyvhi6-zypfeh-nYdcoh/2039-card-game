# 模块1:数据库表设计(完整修订版 v2.0)

> **本版说明**:基于 2026-07-22 详细截图全面修订。核心变更:卡牌属性由 DEF(防御)改为 HP(生命值),引入 `card_pool` 独立卡池定义表,新增 `user_decks`(20张固定卡组)、`battle_records`(对战记录)、`purchase_orders`(充值订单)、`rank_season`(赛季管理)等表,修正 ER 关系。

---

## 1. ER图与实体关系

### 1.1 核心实体列表

| 实体 | 说明 | 主键 |
|------|------|------|
| `countries` | 24个参战国 | `country_id` |
| `users` | 玩家账户(关联主站 user_id) | `user_id` |
| `card_pool` | 全局卡池定义(所有卡牌元数据) | `card_id` |
| `user_cards` | 玩家持有的卡牌(持有数量) | `id` |
| `user_decks` | 玩家卡组(固定20张) | `id` |
| `battle_records` | 对战记录 | `id` |
| `matchmaking_queue` | 匹配队列 | `user_id` |
| `sync_log` | 主站数据同步日志 | `id` |
| `purchase_orders` | 充值/购买订单 | `order_id` |
| `daily_tasks` | 每日任务记录 | `id` |
| `rank_season` | 赛季信息 | `id` |

### 1.2 ER 关系描述

```
countries (country_id PK)
  ├── users.country_id          → N:1
  ├── users.ally_country_id    → N:1(盟国)
  └── card_pool.country_id     → 1:N

users (user_id PK)
  ├── user_cards.user_id       → 1:N
  ├── user_decks.user_id       → 1:N
  ├── battle_records.user_id   → 1:N(作为玩家A)
  ├── battle_records.opponent_id → 1:N(作为玩家B)
  ├── sync_log.user_id         → 1:N
  ├── matchmaking_queue.user_id → 1:1(一个玩家一条队列)
  ├── purchase_orders.user_id  → 1:N
  ├── daily_tasks.user_id      → 1:N
  └── rank_season(独立表,无FK)

card_pool (card_id PK)
  └── user_cards.card_id       → 1:N

user_decks (id PK)
  └── battle_records.user_deck_id → 1:N(记录本场使用的卡组)
```

---

## 2. 完整建表语句(SQLite)

### 2.1 `countries` - 国家表

```sql
CREATE TABLE countries (
    country_id    INTEGER PRIMARY KEY,               -- 主站 country_id
    country_name TEXT     NOT NULL,
    country_code TEXT     NOT NULL,                  -- SRC / TAC / NEU
    alignment    TEXT     NOT NULL,                  -- covenant/ally/neutral
    treasury_cap INTEGER  DEFAULT 10000000000000,    -- 国库上限 10万亿
    tier         INTEGER  DEFAULT 4,                 -- 科技梯队 1-4
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX idx_countries_code  ON countries(country_code);
CREATE INDEX idx_countries_tier  ON countries(tier);

-- 24国数据
INSERT INTO countries (country_id, country_name, country_code, alignment, tier) VALUES
-- 协约国 SRC (covenant)
(13, '白迁共制共和国',     'SRC', 'covenant', 1),
(14, '伊希维亚王国',        'SRC', 'covenant', 2),
(15, '葡萄牙王国',          'SRC', 'covenant', 2),
(16, '拿加帝国',           'SRC', 'covenant', 3),
(21, '丹北王国',           'SRC', 'covenant', 4),
-- 同盟国 TAC (ally)
(17, '大累共和国',         'TAC', 'ally', 1),
(18, '末国',               'TAC', 'ally', 2),
(19, '无黑人民共和国',     'TAC', 'ally', 3),
(20, '拿加共和国',         'TAC', 'ally', 4),
(22, '加大共和国',         'TAC', 'ally', 2),
(23, '北末国',             'TAC', 'ally', 3),
(24, '墨东哥联合共和国',   'TAC', 'ally', 3),
(31, '南非联邦',           'TAC', 'ally', 3),
(32, '巴西联邦共和国',     'TAC', 'ally', 3),
(34, '意大利共和国',       'TAC', 'ally', 2),
(35, '印度共和国',         'TAC', 'ally', 2),
-- 中立国 NEU (neutral)
(25, '矿国',               'NEU', 'neutral', 1),
(26, '戴荷兰国',           'NEU', 'neutral', 3),
(27, '卡塔赫纳共和国',     'NEU', 'neutral', 3),
(28, '无黑共和国流亡政府', 'NEU', 'neutral', 4),
(29, '冈比亚',             'NEU', 'neutral', 4),
(33, '哈马共和国',         'NEU', 'neutral', 4);
```

### 2.2 `users` - 玩家表

```sql
CREATE TABLE users (
    user_id          INTEGER PRIMARY KEY,               -- 主站 user_id
    game_username    TEXT    UNIQUE,
    country_id       INTEGER NOT NULL REFERENCES countries(country_id),
    ally_country_id  INTEGER REFERENCES countries(country_id),
    rank_score       INTEGER  DEFAULT 0,
    rank_name        TEXT    DEFAULT '新兵',
    season_score     INTEGER  DEFAULT 0,               -- 本赛季积分
    -- 无黑元余额(玩家账户,独立于主站国库)
    game_balance     INTEGER  DEFAULT 0                -- 无黑元余额
                    CHECK(game_balance BETWEEN 0 AND 100000000000),  -- 0 ~ 1000亿
    -- 每日战斗计数（0点重置）
    daily_battle_count INTEGER DEFAULT 0,              -- 当日已战斗场次
    daily_battle_date  TEXT,                           -- YYYY-MM-DD（计数归属日）
    -- 投降计数（防刷，每日0点重置）
    surrender_count    INTEGER DEFAULT 0,              -- 当日投降次数
    created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_login       DATETIME
);

-- 余额阈值常量(应用层判断,非SQL约束)
--   软上限警告:500亿(50000000000)→ 提示"国库接近满仓"
--   硬上限阻断:1000亿(100000000000)→ 每日任务/战斗奖励停止入账,提示去购买卡包
```

### 2.3 `card_pool` - 全局卡池定义表 【新增核心表】

```sql
CREATE TABLE card_pool (
    card_id        TEXT PRIMARY KEY,   -- 例: baqian_l7_bomber_001
    name           TEXT    NOT NULL,                      -- 卡牌名称
    country_id     INTEGER NOT NULL REFERENCES countries(country_id),
    country_code   TEXT    NOT NULL,                      -- SRC/TAC/NEU
    tech_category  TEXT    NOT NULL,                     -- infantry/tank/fighter...
    tech_level     INTEGER NOT NULL CHECK(tech_level BETWEEN 1 AND 8),
    rarity         INTEGER NOT NULL CHECK(rarity IN (2,3,4,5)),
        -- 2=内部档案 ★★, 3=保密档案 ★★★,
        -- 4=机密档案 ★★★★, 5=核心档案 ★★★★★
    cost           INTEGER NOT NULL,                      -- 国力消耗
    atk            INTEGER NOT NULL,                      -- 攻击力
    hp             INTEGER NOT NULL,                      -- 生命值 【DEF→HP】
    range          INTEGER DEFAULT 1,                      -- 射程
        -- 1=近战, 2=中程, 3=远程, 4=洲际(可攻击任意车道)
    abilities_json TEXT,                                   -- JSON技能数组
    art_prompt     TEXT,                                  -- AI生图提示词
    created_at     DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX idx_card_pool_country  ON card_pool(country_id);
CREATE INDEX idx_card_pool_level    ON card_pool(tech_level);
CREATE INDEX idx_card_pool_rarity   ON card_pool(rarity);
CREATE INDEX idx_card_pool_category ON card_pool(tech_category);
```

### 2.4 `user_cards` - 玩家持有卡牌表

```sql
CREATE TABLE user_cards (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(user_id),
    card_id     TEXT    NOT NULL REFERENCES card_pool(card_id),
    quantity    INTEGER DEFAULT 1,
    obtained_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, card_id)
);
```

### 2.5 `user_decks` - 玩家卡组表 【新增】

```sql
CREATE TABLE user_decks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    deck_name       TEXT    NOT NULL,                     -- 卡组名称
    deck_cards_json TEXT    NOT NULL,                     -- 固定20个 card_id 的JSON数组
    is_active       INTEGER DEFAULT 0,                   -- 1=当前使用
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

> **设计要点**:对战前必须组建20张固定卡组,从 `user_cards` 中选取。每次对战记录引用本场使用的卡组ID,便于回放分析。

### 2.6 `battle_records` - 对战记录表 【新增】

```sql
CREATE TABLE battle_records (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,                     -- 玩家A
    opponent_id    INTEGER NOT NULL,                     -- 玩家B
    user_deck_id   INTEGER NOT NULL,                     -- 玩家使用的卡组ID
    result          TEXT    NOT NULL CHECK(result IN ('win','lose','draw')),
    score_change    INTEGER NOT NULL,                     -- 积分变化量
    rank_before     TEXT,
    rank_after      TEXT,
    lines_won       INTEGER,                              -- 赢了几条线
    duration_sec    INTEGER,
    played_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)    REFERENCES users(user_id),
    FOREIGN KEY (opponent_id) REFERENCES users(user_id),
    FOREIGN KEY (user_deck_id) REFERENCES user_decks(id)
);
```

### 2.7 `matchmaking_queue` - 匹配队列 【新增】

```sql
CREATE TABLE matchmaking_queue (
    user_id    INTEGER PRIMARY KEY,                       -- 以user_id为主键
    country_id INTEGER NOT NULL REFERENCES countries(country_id),
    rank_score INTEGER NOT NULL,
    queued_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### 2.8 `sync_log` - 主站数据同步日志 【新增 + status/error_msg】

```sql
CREATE TABLE sync_log (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id                INTEGER NOT NULL REFERENCES users(user_id),
    main_balance_before    INTEGER,                       -- 同步前主站国库余额
    national_tech_snapshot TEXT,                         -- JSON:国家科技快照
    map_units_snapshot     TEXT,                          -- JSON:map_units快照
    status                 TEXT    DEFAULT 'success',     -- success / failed / partial
    error_msg              TEXT,                          -- 失败原因
    synced_at              DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 若已建表需补列:
-- ALTER TABLE sync_log ADD COLUMN status TEXT DEFAULT 'success';
-- ALTER TABLE sync_log ADD COLUMN error_msg TEXT;
```

> **设计要点**:每次主站数据同步时,记录本次同步内容的历史快照,用于审计和对账。
> `status`/`error_msg` 用于追踪同步健康度(成功/失败/部分成功)。

### 2.9 `purchase_orders` - 购买订单表 【修订:无黑元】

```sql
CREATE TABLE purchase_orders (
    order_id    TEXT PRIMARY KEY,                         -- game_order_id,防重复扣款
    user_id     INTEGER NOT NULL REFERENCES users(user_id),
    pack_code   TEXT    NOT NULL,                         -- 卡包代码
    amount      INTEGER NOT NULL                         -- 单位:无黑元(游戏内货币!不是人民币也不是万亿)
                CHECK(amount BETWEEN 0 AND 10000000000),  -- 0 ~ 100亿 无黑元
    status      TEXT    DEFAULT 'pending',                 -- pending/paid/refunded
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    paid_at     DATETIME
);
```

> **重要**:`amount` 单位是**无黑元**(游戏内货币),不是人民币、也不是万亿级国库资金。
> 取值范围 0 ~ 100亿 无黑元(`CHECK(amount BETWEEN 0 AND 10000000000)`)。
>
> **卡包定价参考(无黑元)**:
> | 卡包 | 等级范围 | 价格(无黑元) |
> |------|---------|--------------|
> | L1-L2 基础包 | 内部档案 | 500,000(50万) |
> | L3-L4 稀有包 | 保密档案 | 2,000,000(200万) |
> | L5-L6 史诗包 | 机密档案 | 8,000,000(800万) |
> | L7-L8 传说包 | 核心档案 | 50,000,000(5000万) |
> | L8 终极包 | 顶级核心 | 200,000,000(2亿) |
>
> **主站国库(9万亿级)由主站 `treasury` 字段处理,游戏数据库不存储国库。**
> 游戏库仅保存「扣款后余额」的**展示值**(见 `user_treasury.treasury_display`)。

### 2.10 `daily_tasks` - 每日任务记录 【修订版】

```sql
CREATE TABLE daily_tasks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(user_id),
    task_date     TEXT    NOT NULL,   -- YYYY-MM-DD
    task_type     TEXT    NOT NULL,   -- daily_login / daily_play_1 / daily_win_1 / daily_use_5_countries
    reward_amount INTEGER NOT NULL,   -- 本任务奖励（无黑元），建任务时写入
    completed     INTEGER DEFAULT 0,  -- 0=未完成 1=已完成
    rewarded      INTEGER DEFAULT 0,  -- 0=未发奖 1=已发奖
    UNIQUE(user_id, task_date, task_type)
);

-- 每日任务奖励配置（方案A：万级单位）
--   daily_login            登录：      +5万   (50000)
--   daily_play_1           完成1场：   +15万  (150000)
--   daily_win_1            胜1场：     +30万  (300000)
--   daily_use_5_countries  用5国卡：   +10万  (100000)
--   每日上限：60万无黑元（四项不互斥，可同时领取）
--   每月满勤30天 = 1800万 = **0.18亿**（非1.8亿，1800万=0.18亿）
```

### 2.11 `rank_season` - 赛季表 【新增】

```sql
CREATE TABLE rank_season (
    id          INTEGER PRIMARY KEY,
    season_name TEXT    NOT NULL,   -- "2026-07"
    start_at    DATETIME,
    end_at      DATETIME,
    is_active   INTEGER DEFAULT 0   -- 1=当前赛季
);
```

---

## 3. 辅助索引汇总

```sql
-- card_pool 复合索引(覆盖常用查询)
CREATE INDEX idx_card_pool_country_level ON card_pool(country_id, tech_level);
CREATE INDEX idx_card_pool_rarity_level   ON card_pool(rarity, tech_level);

-- user 相关
CREATE INDEX idx_users_country ON users(country_id);
CREATE INDEX idx_user_cards_user ON user_cards(user_id);

-- battle_records
CREATE INDEX idx_battle_user_date ON battle_records(user_id, played_at DESC);

-- daily_tasks
CREATE INDEX idx_daily_tasks_user_date ON daily_tasks(user_id, task_date);
```

---

## 4. 用户国库快照表(仅展示,无余额字段)

> **说明**:无黑元余额已上移到 `users.game_balance`(上限 1000亿)。
> 本表只存主站国库的**展示快照**,不参与任何扣款逻辑。

```sql
CREATE TABLE user_treasury (
    user_id            INTEGER PRIMARY KEY REFERENCES users(user_id),
    treasury_display   BIGINT,                             -- 主站国库余额快照(展示用,不用于任何逻辑)
    treasury_synced_at DATETIME,                          -- 最近一次同步主站国库时间
    updated_at         DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

> **核心约束**:游戏数据库**不存储主站国库**,只存 `treasury_display`(扣款后的展示值)。
> 所有涉及国库的扣款都通过主站 API 完成,游戏侧仅展示结果。
>
> **无黑元余额** = `users.game_balance`,上限 **1000亿**(`CHECK BETWEEN 0 AND 100000000000`)。
> **单笔交易金额** = `purchase_orders.amount`,上限 **100亿**(`CHECK BETWEEN 0 AND 10000000000`),单笔最大 2亿,足够。
>
> **余额阈值**：软上限 500亿（提示"国库接近满仓"）/ 硬上限 1000亿（每日任务&战斗奖励停止入账）。

### 5.2.1 投降防刷机制

**每日0点重置**：`surrender_count` 从 `users` 表读取，超限后重置为 0。

| 投降次数（当日） | 战斗奖励影响 |
|----------------|------------|
| 0–2 次 | 正常发放 |
| 3–5 次 | **减半**（×0.5），向下取整 |
| ≥6 次 | **清零**，提示"今日投降次数过多，战斗奖励暂停" |

```python
def apply_surrender_penalty(base_reward, user):
    sc = user.surrender_count          # 每日0点重置
    if sc >= 6:   return 0, "今日投降次数过多，战斗奖励暂停"
    if sc >= 3:   return base_reward // 2, "投降次数≥3，奖励减半"
    return base_reward, None
```

> **注意**：`daily_play_1` 每日任务保底奖励（+15万）不受投降惩罚影响，只影响战斗奖励。

---

## 4.1 `unit_cards` - 编制卡全局池(同步自主站 map_units)

```sql
CREATE TABLE unit_cards (
    unit_card_id  TEXT PRIMARY KEY,                       -- 编制卡唯一ID(来自 map_units)
    unit_name     TEXT    NOT NULL,                       -- 编制名称(如:白迁第1近卫师)
    country_id    INTEGER NOT NULL REFERENCES countries(country_id),
    country_code  TEXT    NOT NULL,                       -- SRC/TAC/NEU
    tech_category TEXT    NOT NULL,                      -- 对应科技类型
    tech_level    INTEGER NOT NULL CHECK(tech_level BETWEEN 1 AND 8),
    rarity        INTEGER NOT NULL CHECK(rarity IN (2,3,4,5)),
    atk           INTEGER NOT NULL,
    hp            INTEGER NOT NULL,
    range         INTEGER DEFAULT 1,
    abilities_json TEXT,                                  -- JSON技能数组
    art_prompt    TEXT,
    synced_at     DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

> 编制卡来自主站玩家放置的 `map_units`,通过 `sync_log` 同步。每张 map_unit 对应一张编制卡。

---

## 4.2 `user_unit_cards` - 玩家编制卡持有表 【新增】

```sql
CREATE TABLE user_unit_cards (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    unit_card_id    TEXT    NOT NULL REFERENCES unit_cards(unit_card_id),
    quantity        INTEGER DEFAULT 1,
    source          TEXT    DEFAULT 'map_units',          -- 来源:map_units同步
    obtained_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, unit_card_id)
);
```

> **设计要点**:编制卡(formation card)与普通卡(card_pool)分离存储。
> 编制档案包开出的就是这张表里的卡(来自玩家在主站放置的 map_units)。
> 若玩家无 map_units,编制档案包购买失败并退款(见 module_02 / module_03)。
>
> **关联**:`user_unit_cards.unit_card_id` → `unit_cards.unit_card_id`(全局池)
> `unit_cards` 数据由主站 `map_units` 同步,存于 `sync_log.map_units_snapshot`。

---

## 5. 经济奖励配置(收入来源全表)

> 单位统一为**无黑元**。余额上限 1000亿,软上限 500亿预警。
> 逻辑实现见第三批(module_02 API / module_04 对战核心)。

### 5.1 每日任务(方案A,万级)

| task_type | 条件 | 奖励 | 数值 |
|-----------|------|------|------|
| daily_login | 每日首次登录 | +5万 | 50,000 |
| daily_play_1 | 完成1场对战 | +15万 | 150,000 |
| daily_win_1 | 赢得1场对战 | +30万 | 300,000 |
| daily_use_5_countries | 使用5个不同国家卡牌 | +10万 | 100,000 |
| **每日上限** | 四项累加封顶 | **60万** | 600,000 |

> 每月满勤 30 天 = 1800万 = **0.18亿**
> 攒 1 个 L7传说包(5000万) ≈ 83 天满勤;攒 1 个 L8终极包(2亿) ≈ 333 天满勤。

### 5.2 战斗奖励

| 触发 | 奖励 | 数值 |
|------|------|------|
| 每**胜**1场 | +5万 | 50,000 |
| 3连胜 | +15万 | 150,000 |
| 5连胜 | +30万 | 300,000 |
| **每日胜场封顶** | **10胜**（第11胜不再发放） | — |

**发放规则**：
- **只按胜场计**：输掉不发放战斗奖励
- **保底**：即使10场全败，每日任务 `daily_play_1` 仍给 +15万（保底，不受投降惩罚影响）
- **投降惩罚**（见 §5.2.1）
- **连胜奖励**：独立累加，例如当日胜10场含一次5连胜 → 10×5万 + 30万 = 80万

> 每日战斗奖励上限 ≈ 10胜×5万 + 连胜加成 ≈ 80万+，与每日任务叠加后单日最高约 140万。

### 5.3 周结算(每周日 24:00)

| 条件 | 奖励 | 数值 |
|------|------|------|
| 本周胜场 ≥ 10 | +50万 | 500,000 |
| 本周胜场 ≥ 25 | +200万 | 2,000,000 |
| 本周胜率 ≥ 60% | +100万 | 1,000,000 |
> 三项条件可叠加,周结算单周最高 +350万。

### 5.4 赛季结算

| 达到段位 | 奖励 | 数值 |
|---------|------|------|
| 尉官(少尉~上尉) | +100万 | 1,000,000 |
| 校官(少校~上校) | +300万 | 3,000,000 |
| 将官(少将~大将) | +1000万 | 10,000,000 |
| 统帅(顶级) | +3000万 | 30,000,000 |

### 5.5 余额阈值处理

```python
SOFT_CAP = 50_0000_0000   # 500亿
HARD_CAP = 100_0000_0000  # 1000亿

def grant(user, amount):
    if user.game_balance >= HARD_CAP:
        return False, "国库已满,请先购买卡包"
    user.game_balance = min(user.game_balance + amount, HARD_CAP)
    if user.game_balance >= SOFT_CAP:
        notify("国库接近满仓")   # 软上限仅提示
    return True, None
```

---

## 6. 关键字段含义速查

| 字段 | 表 | 含义 |
|------|-----|------|
| `rarity = 2` | card_pool | ★★ 内部档案(普通) |
| `rarity = 3` | card_pool | ★★★ 保密档案(稀有) |
| `rarity = 4` | card_pool | ★★★★ 机密档案(史诗) |
| `rarity = 5` | card_pool | ★★★★★ 核心档案(传说) |
| `range = 1` | card_pool | 近战(仅相邻车道) |
| `range = 2` | card_pool | 中程(2格内) |
| `range = 3` | card_pool | 远程(全场) |
| `range = 4` | card_pool | 洲际打击(可攻击任意车道) |
| `deck_cards_json` | user_decks | 固定20个 card_id 的 JSON 数组 |
| `abilities_json` | card_pool | JSON技能数组 `[{"type":"passive/trigger","name":"...","desc":"..."}]` |
| `art_prompt` | card_pool | AI生成卡面图的英文提示词 |
