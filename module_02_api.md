# 模块 2：API 接口设计（第三批修订版）

> **基于 2026-07-23 第三批开发提示词完整重写**。与第一批 v2.0 版有重大变更：
> - 误差码由字符串改为数值型（4001~5003）
> - 经济单位改为"无黑元"，卡包价格降至万~亿级
> - 对战由 Socket.IO 改为原生 WebSocket（wss://）
> - 新增匹配队列、投降惩罚等机制

---

## 1. API 架构概览

### 1.1 基础信息

| 项目 | 值 |
|------|-----|
| Base URL | `https://<游戏域名>/api` |
| 认证方式 | JWT Token（登录时从主站换取，有效期 7 天） |
| 请求格式 | `Content-Type: application/json` |
| 响应格式 | `{ "code": 0, "message": "success", "data": {...} }` |
| WebSocket | `wss://<游戏域名>/ws/battle?token=<game_token>` |

### 1.2 JWT 流程

```
1. 玩家在主站登录 → 拿到主站 session
2. 游戏客户端 POST /api/auth/login → 传入主站凭证
3. 游戏服务器调用主站 /api/auth/verify_token → 验证身份
4. 游戏服务器签发 game_token (JWT, 7天有效)
5. 后续请求携带 Authorization: Bearer <game_token>
6. WebSocket 连接通过 query string 传 token
```

### 1.3 统一响应格式

```json
// 成功
{ "code": 0, "message": "success", "data": { ... } }

// 错误
{ "code": 4001, "message": "无黑元余额不足", "data": {} }
```

### 1.4 错误码表

| 码 | 含义 | 说明 |
|----|------|------|
| 0 | 成功 | 一切正常 |
| 4001 | 无黑元余额不足 | 购买卡包时余额 < 价格 |
| 4002 | 段位不够 | 卡包/功能需要特定段位 |
| 4003 | 牌组无效 | 不符合固定20张规则 |
| 4004 | 卡牌未解锁 | 试图使用未拥有的卡 |
| 4005 | 余额已达上限 | 已达 1000 亿硬上限 |
| 5001 | 主站扣款超时 | 主站 API 超时/不可达 |
| 5002 | 战斗异常 | WebSocket 对战异常 |
| 5003 | 投降次数过多 | 今日投降 ≥ 6 次 |

---

## 2. 账号 & 同步接口

### 2.1 游戏登录

**`POST /api/auth/login`**

请求：
```json
{
  "main_username": "白迁战士",
  "main_password": "********"
}
```

响应 data：
```json
{
  "game_token": "eyJhbGciOiJIUzI1NiIs...",
  "user": {
    "user_id": 1001,
    "game_username": "白迁战士",
    "country_id": 13,
    "country_name": "白迁共制共和国",
    "country_code": "SRC",
    "alignment": "covenant",
    "ally_country_id": 14,
    "ally_country_name": "伊希维亚王国",
    "national_tech": {
      "infantry": 7,
      "fighter": 8,
      "bomber": 6,
      "tank": 7,
      "artillery": 5,
      "anti_air": 6,
      "destroyer": 4,
      "cruiser": 5,
      "submarine": 3,
      "aircraft_carrier": 2,
      "missile": 4,
      "nuclear": 1
    },
    "map_units_count": 12,
    "game_balance": 250000000,
    "rank_score": 7500,
    "rank_name": "少校"
  }
}
```

登录流程：
1. 游戏服务器向主站 `POST /api/auth/verify_token` 验证凭证
2. 查询或创建 `users` 记录
3. 拉取 `GET /api/profile/game_data` 获取国家/科技/阵营
4. 同步 `GET /api/map/units` → 写入 `unit_cards`
5. 签发 game_token → 返回客户端

### 2.2 数据同步

**`GET /api/sync`**

请求头：`Authorization: Bearer <game_token>`

响应 data：
```json
{
  "national_tech": {                     -- 同步最新科技树
    "infantry": 7,
    "fighter": 8
  },
  "map_units_delta": {                  -- 编制卡增量同步
    "new": [
      { "unit_id": 38, "unit_name": "第38集团军", "type": "infantry", "strength": 100 }
    ],
    "removed": [ 101 ]
  },
  "main_treasury": 9000000000000,       -- 主站国库余额（展示用，只读）
  "sync_time": "2026-07-23T12:19:00Z"
}
```

**同步策略**：登录时 1 次 + 手动点击「同步」按钮触发，不做定时轮询。
游戏服务器内部调用：
- `GET /api/profile/game_data` → 科技树
- `GET /api/map/units` → 编制卡
- `GET /api/economy/balance` → 国库（仅展示）

---

## 3. 卡包商城接口

### 3.1 获取卡包列表

**`GET /api/packs/list`**

响应 data：
```json
{
  "country_packs": [
    {
      "pack_code": "SRC_L1_REC",
      "pack_name": "「白迁·新兵训练营 L1」",
      "country_id": 13,
      "tech_range": "L1-L2",
      "rarity_range": "★★-★★★",
      "price": 500000,
      "open_count": 5,
      "guarantee": "保底1张★★★"
    },
    {
      "pack_code": "SRC_L8_ULTIMATE",
      "pack_name": "「白迁·终极档案 L8」",
      "country_id": 13,
      "tech_range": "L8",
      "rarity_range": "★★★★★",
      "price": 200000000,
      "open_count": 5,
      "guarantee": "保底1张★★★★★"
    }
  ],
  "ally_packs": [
    {
      "pack_code": "TAC_L4_RARE",
      "pack_name": "「盟国·保密档案 L4」",
      "country_id": null,
      "tech_range": "L3-L4",
      "price": 2000000,
      "open_count": 5,
      "guarantee": "保底1张★★★"
    }
  ],
  "my_balance": 250000000,
  "balance_cap": 100000000000,
  "cap_warning": false
}
```

`cap_warning`：`game_balance ≥ 500亿` 时为 `true`（软上限提示）。

**卡包价格表**：

| 卡包 | 等级范围 | 价格（无黑元） |
|------|---------|--------------|
| L1-L2 基础包 | ★★-★★★ | 500,000（50万） |
| L3-L4 稀有包 | ★★-★★★★ | 2,000,000（200万） |
| L5-L6 史诗包 | ★★★-★★★★★ | 8,000,000（800万） |
| L7-L8 传说包 | ★★★★-★★★★★ | 50,000,000（5000万） |
| L8 终极包 | ★★★★★ | 200,000,000（2亿） |

### 3.2 购买卡包

**`POST /api/packs/buy`**

请求：
```json
{
  "pack_code": "SRC_L7_LEGEND",
  "quantity": 1
}
```

响应（成功）：
```json
{
  "code": 0,
  "data": {
    "order_id": "GAME_20260723_001",
    "pack_name": "「白迁·战略解密 L7」",
    "deducted_amount": 50000000,
    "my_balance_remain": 200000000,
    "cards_obtained": [
      {
        "card_id": "baqian_l7_bomber_001",
        "name": "白迁第1战略轰炸师",
        "rarity": 5,
        "rarity_name": "★★★★★",
        "is_new": true
      }
    ],
    "guarantee_triggered": true,
    "guarantee_card": { "card_id": "...", "name": "..." }
  }
}
```

响应（余额不足）：
```json
{ "code": 4001, "message": "无黑元余额不足" }
```

响应（已达硬上限）：
```json
{ "code": 4005, "message": "余额已达上限（1000亿），请先购买卡包" }
```

**购买流程（严格顺序）**：

```
1. 游戏侧生成 order_id（格式：GAME_YYYYMMDD_NNN）
2. 验证 pack_code 存在、玩家段位达标
3. 验证 game_balance ≥ price × quantity
4. 调用主站 POST /api/economy/deduct（幂等扣款）
   └─ 超时/失败 → 响应 5001，不发放卡牌
5. 游戏侧扣减 game_balance
6. 开包算法 → 生成 cards_obtained 数组
7. 写入 user_cards（已有卡→quantity+1，新卡→INSERT）
8. 返回结果
```

**任何步骤失败，均不发放卡牌，已扣款通过主站幂等 order_id 退款。**

---

## 4. 卡库 & 牌组接口

### 4.1 查询卡牌库

**`GET /api/cards`**

查询参数：
| 参数 | 类型 | 可选 | 说明 |
|------|------|------|------|
| `category` | string | ✓ | 科技类型筛选（infantry/tank/...） |
| `rarity` | int | ✓ | 稀有度筛选（2/3/4/5） |
| `country` | int | ✓ | 国家ID筛选 |
| `sort` | string | ✓ | 排序：`atk_desc` / `hp_desc` / `cost_asc` |
| `page` | int | ✓ | 页码（默认 1） |
| `page_size` | int | ✓ | 每页数量（默认 20） |

响应 data：
```json
{
  "total_count": 127,
  "cards": [
    {
      "card_id": "baqian_l7_bomber_001",
      "name": "白迁第1战略轰炸师",
      "country_name": "白迁共制共和国",
      "country_code": "SRC",
      "tech_category": "bomber",
      "tech_level": 7,
      "rarity": 5,
      "rarity_name": "★★★★★",
      "cost": 7,
      "atk": 84,
      "hp": 56,
      "range": 3,
      "abilities": [ ... ],
      "quantity": 2,
      "is_new": false
    }
  ],
  "collection_progress": {
    "owned": 127,
    "total_in_pool": 892,
    "percentage": 14.2
  }
}
```

**属性固定**：`atk = tech_level × 12`，`hp = tech_level × 8`，无随机。
同一 `card_id` 在不同玩家手中数值相同。

### 4.2 创建/更新牌组

**`POST /api/decks`**

请求：
```json
{
  "deck_name": "白迁轰炸机流",
  "deck_cards": [
    "baqian_l7_bomber_001",
    "baqian_l7_bomber_002",
    "baqian_l4_tank_001",
    "baqian_l3_infantry_001",
    ... 共 20 个 card_id
  ]
}
```

**牌组规则**：
- 固定 **20 张**（不多不少）
- 同 `card_id` 最多 **3 张**
- 编制卡（`unit_card_id`）最多 **3 张**
- 所有卡牌必须是玩家已拥有的（`user_cards.quantity ≥ 1` 或 `user_unit_cards.quantity ≥ 1`）

响应：
```json
{ "code": 0, "data": { "deck_id": 5, "deck_name": "白迁轰炸机流", "valid": true } }
```

失败：
```json
{ "code": 4003, "message": "牌组无效：需固定20张" }
{ "code": 4004, "message": "卡牌未解锁：baqian_l8_nuclear_001" }
```

---

## 5. 匹配 & 天梯接口

### 5.1 进入匹配队列

**`POST /api/match/enter`**

请求：
```json
{ "deck_id": 3 }
```

响应：
```json
{ "code": 0, "data": { "status": "searching", "estimated_wait": 30 } }
```

### 5.2 取消匹配

**`POST /api/match/cancel`**

响应：
```json
{ "code": 0, "data": { "status": "cancelled" } }
```

### 5.3 查询匹配状态

**`GET /api/match/status`**

**轮询策略**：前端每 **2 秒** GET 一次。

匹配中：
```json
{ "code": 0, "data": { "status": "searching", "estimated_wait": 30 } }
```

匹配成功：
```json
{
  "code": 0, "data": {
    "status": "matched",
    "battle_id": "BT_20260723_001",
    "opponent": {
      "user_id": 1002,
      "game_username": "大累之盾",
      "country_name": "大累共和国",
      "rank_name": "上尉"
    },
    "tech_modifier": {
      "atk_multiplier": 1.0,
      "hp_multiplier": 1.0
    }
  }
}
```

### 5.4 匹配规则

```
1. 同阵营内匹配（协约/同盟/中立各自独立匹配池）
2. 段位分差距 ±300 内
3. 30 秒无匹配 → 扩到 ±500
4. 60 秒无匹配 → 提示"是否跨段位匹配"
```

---

## 6. WebSocket 实时对战

### 6.1 连接

```
wss://<游戏域名>/ws/battle?token=<game_token>
```

**鉴权**：服务端验证 token，无效则直接断开。

### 6.2 消息类型（完整字典）

#### 6.2.1 客户端 → 服务端

| 消息类型 | 说明 | 载荷 |
|----------|------|------|
| `place_card` | 出牌 | `{ "lane": 1-5, "card_id": "baqian_l7_bomber_001" }` |
| `remove_card` | 从车道撤回手牌 | `{ "lane": 1-5, "card_index": 0 }` |
| `use_ability` | 使用卡牌技能 | `{ "card_id": "...", "target_lane": 2 }` |
| `activate_unit_ability` | 使用编制卡技能 | `{ "card_id": "unit_38_army", "target_lane": 3 }` |
| `timer_extend_request` | 申请延时（限1次/回合，消耗1国力） | `{}` |
| `surrender` | 投降 | `{}` |

#### 6.2.2 服务端 → 客户端

| 消息类型 | 说明 | 载荷 |
|----------|------|------|
| `turn_start` | 回合开始 | `{ "turn": 2, "draw_cards": [...], "energy": 8, "timer": 90 }` |
| `opponent_placed` | 敌方出牌（可见） | `{ "lane": 2, "card_id": "...", "is_visible": true }` |
| `opponent_placed_hidden` | 敌方出牌（隐藏） | `{ "lane": 3 }` |
| `turn_end_warning` | 倒计时10秒警告 | `{ "remaining": 10 }` |
| `lane_result` | 单线结算结果 | `{ "turn": 1, "lane": 1, "result": "a_wins", "atk_a": 120, "atk_b": 95 }` |
| `battle_end` | 战斗结束 | `{ "winner_id": 1001, "result": "win", "rank_score_delta": 24, "rewards": {...} }` |
| `opponent_disconnected` | 对方断线 | `{ "remaining": 60 }` |
| `surrender_received` | 收到投降 | `{ "from": "opponent", "remaining": 5 }` |

### 6.3 battle_end 奖励格式

```json
{
  "type": "battle_end",
  "winner_id": 1001,
  "result": "win",
  "rank_score_delta": 24,
  "rewards": {
    "win": 50000,
    "streak": 150000,
    "daily_battle_left": 9
  }
}
```

---

## 7. 每日任务接口

### 7.1 获取每日任务

**`GET /api/tasks/daily`**

响应：
```json
{
  "code": 0,
  "data": {
    "date": "2026-07-23",
    "tasks": [
      {
        "task_id": "daily_login",
        "desc": "登录游戏",
        "progress": "1/1",
        "completed": true,
        "rewarded": true,
        "reward": { "amount": 50000 }
      },
      {
        "task_id": "daily_play_1",
        "desc": "完成1场战斗",
        "progress": "0/1",
        "completed": false,
        "rewarded": false,
        "reward": { "amount": 150000 }
      },
      {
        "task_id": "daily_play_3",
        "desc": "完成3场战斗",
        "progress": "1/3",
        "completed": false,
        "rewarded": false,
        "reward": { "amount": 300000 }
      },
      {
        "task_id": "daily_win_1",
        "desc": "获胜1场",
        "progress": "1/1",
        "completed": true,
        "rewarded": true,
        "reward": { "amount": 300000 }
      },
      {
        "task_id": "daily_win_3",
        "desc": "获胜3场",
        "progress": "0/3",
        "completed": false,
        "rewarded": false,
        "reward": { "amount": 500000 }
      },
      {
        "task_id": "daily_use_5_countries",
        "desc": "在牌组中使用5个不同国家卡牌",
        "progress": "0/5",
        "completed": false,
        "rewarded": false,
        "reward": { "amount": 100000 }
      },
      {
        "task_id": "daily_kill_3_nuclear",
        "desc": "摧毁3个核打击装置",
        "progress": "0/3",
        "completed": false,
        "rewarded": false,
        "reward": { "amount": 500000 }
      }
    ],
    "total_today": 1900000,
    "daily_tasks_list": [
      { "task_id": "daily_login",       "desc": "登录游戏",               "reward": 50000 },
      { "task_id": "daily_play_1",      "desc": "完成1场战斗",          "reward": 150000 },
      { "task_id": "daily_play_3",      "desc": "完成3场战斗",          "reward": 300000 },
      { "task_id": "daily_win_1",       "desc": "获胜1场",             "reward": 300000 },
      { "task_id": "daily_win_3",       "desc": "获胜3场",             "reward": 500000 },
      { "task_id": "daily_use_5_countries", "desc": "使用5个不同国家卡牌", "reward": 100000 },
      { "task_id": "daily_kill_3_nuclear", "desc": "摧毁3个核打击装置",    "reward": 500000 }
    ]
    "my_balance": 250000000,
    "cap_warning": false
  }
}
```

**任务不互斥**：`daily_play_1` 和 `daily_win_1` 可同时完成并领取。

### 7.2 领取任务奖励

**`POST /api/tasks/daily/claim`**

请求：
```json
{ "task_id": "daily_login" }
```

成功：
```json
{ "code": 0, "data": { "claimed": true, "reward_amount": 50000, "new_balance": 250050000 } }
```

已达硬上限：
```json
{ "code": 4005, "message": "余额已达上限（1000亿），请先购买卡包" }
```

---

## 8. 段位与结算接口

### 8.1 段位体系参考

| 段位 | 积分范围 | 胜+分 | 负−分 |
|------|---------|-------|-------|
| 新兵 | 0–999 | 20 | 10 |
| 下士 | 1000–1999 | 22 | 11 |
| 中士 | 2000–2999 | 24 | 12 |
| 少尉 | 3000–3999 | 25 | 14 |
| 中尉 | 4000–4999 | 25 | 15 |
| 上尉 | 5000–5999 | 26 | 16 |
| 少校 | 6000–6999 | 27 | 17 |
| 中校 | 7000–7999 | 28 | 18 |
| 上校 | 8000–8999 | 29 | 19 |
| 少将 | 9000–9999 | 30 | 20 |
| 中将 | 10000–11999 | 30 | 22 |
| 上将 | 12000–13999 | 31 | 24 |
| 大将 | 14000+ | 32 | 26 |

### 8.2 赛季结算奖励（无黑元）

| 段位 | 赛季奖励 |
|------|---------|
| 尉官（少尉~上尉） | +100万 |
| 校官（少校~上校） | +300万 |
| 将官（少将~大将） | +1000万 |
| 统帅（大将≥18000） | +3000万 |

---

## 9. 主站 API 对接清单

### 9.1 必开接口

#### 【1.1】`POST /api/auth/verify_token`

游戏服务器验证主站凭证。

```json
// 请求
{ "token": "main_site_jwt..." }

// 响应
{ "valid": true, "user_id": 1001, "username": "白迁战士" }
```

#### 【1.2】`GET /api/profile/game_data`

拉取玩家国家、科技树等游戏数据。

```
Authorization: Bearer <player_token>
```

```json
{
  "user_id": 1001,
  "country_id": 13,
  "country_name": "白迁共制共和国",
  "alignment": "covenant",
  "country_tier": 1,
  "national_tech": {
    "infantry": 7,
    "light_tank": 6,
    ...
  }
}
```

#### 【1.3】`GET /api/economy/balance`

```json
{ "balance": 9450000000000 }
```

单位：无黑元（万亿级）。仅用 `treasury_display` 展示。

#### 【1.4】`POST /api/economy/deduct`（幂等·关键）

> **这是整个对接中最关键的接口**，所有卡包购买都依赖它。

```json
// 请求
{
  "order_id": "GAME_20260723_001",   // 幂等 key，游戏侧生成
  "amount": 50000000,                  // 扣款金额（无黑元）
  "reason": "购买「白迁·战略解密 L7」卡包",
  "idempotent": true
}

// 响应（成功扣款）
{ "success": true, "new_balance": 9400000000000 }

// 响应（余额不足）
{ "success": false, "error": "insufficient_balance" }

// 响应（幂等返回，相同 order_id 重复调用）
{ "success": true, "new_balance": 9400000000000, "note": "订单已存在" }
```

规则：
- `order_id = GAME_YYYYMMDD_NNN`，全局唯一
- 主站以 `order_id` 为幂等 key，相同 `order_id` 重复调用返回相同 `new_balance`
- 主站记录 `order_id` 至少 **30 天**
- 游戏服务器到主站建议走 **内网**，防 DDoS 和作弊

#### 【1.5】`GET /api/map/units`

```json
{
  "units": [
    { "unit_id": 38, "name": "第38集团军", "type": "infantry", "strength": 100 },
    { "unit_id": 101, "name": "东海舰队", "type": "navy", "strength": 85 }
  ]
}
```

规则：`strength < 30` 的单位不生成编制卡。

### 9.2 可选接口

#### 【2.1】`POST /gameserver/webhook/tech_upgrade` (Webhook)

当玩家任意科技从 L5→L6 或 L7→L8 时，主站推送给游戏服务器。

```json
{
  "user_id": 1001,
  "category": "bomber",
  "new_level": 8
}
```

游戏处理：更新科技树权限 → 解锁对应 L8 编档卡包。

#### 【2.2】`POST /api/gameserver/season_reward_claim`

```json
{
  "user_id": 1001,
  "reward_type": "tech_research_reduction",
  "value": 604800
}
```

说明：`value = 604800` 表示研究时间减少 604800 秒（1 周）。
严格鉴权（游戏服务器专用 token），防玩家伪造。

### 9.3 对接建议

| 项目 | 建议 |
|------|------|
| 服务器 | 游戏与主站部署在同一内网 |
| 扣款 API | 1.4 走内网，防 DDoS 和作弊 |
| JWT | 游戏 JWT 独立签发，有效期 7 天 |
| API 前缀 | 建议主站提供 `/gameserver/` 专用前缀 |
| 同步周期 | 登录时 1 次 + 手动「同步」，不做定时轮询 |

---

## 附：WebSocket 对战斗端状态机

```
IDLE → MATCHING (POST /api/match/enter)
     → IN_BATTLE (wss 连接 + turn_start 消息)
         → PLAYER_TURN (对方不可见，90s 计时器)
             → place_card (任意次)
             → remove_card (任意次)
             → use_ability (任意次)
             → timer_extend (限1次/回合)
             → (90s 超时自动 end_turn)
         → OPPONENT_TURN (等待对方，己方只看隐藏信号)
             → opponent_placed_hidden
             → opponent_placed (只有结算后可见)
         → LANE_RESOLVE (双方结束 → 5 线依次结算)
             → lane_result × 5
         → (检查胜负) → WIN/LOSE → battle_end
         → (未分胜负) → 下一回合 turn_start
     → DISCONNECT (60s 等待重连)
     → SURRENDER (立即判负)
     → IDLE
```

---

**文档版本**: v3.0  
**最后更新**: 2026-07-23  
**基于**: 第三批开发提示词 + module_01_database v2.0
