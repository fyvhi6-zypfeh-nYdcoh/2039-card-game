# 模块 4：对战核心逻辑（第三批修订版）

> **基于 2026-07-23 第三批开发提示词完整重写**。核心规则与第一批 v1.0 有重大差异：
> - 国力从「每回合=回合数，上限10」改为「初始6，每回合+1，上限12」
> - 对决从 `ATK+DEF` 总战力比较改为 **纯 ATK 比较**
> - 车道结算为每回合 5 线依次结算
> - 新增投降惩罚/断线处理/防作弊体系

---

## 1. 对战准备

### 1.1 核心参数

| 参数 | 值 |
|------|-----|
| 牌组 | 固定 **20 张**（不多不少） |
| 初始手牌 | 从牌组 **随机抽 5 张** |
| 初始国力 | **6 点**（第 1 回合） |
| 国力增长 | 每回合 +1，上限 **12 点** |
| 车道数 | 双方各 **5 条**（Lane 1–5） |
| 编制卡入场 | 最多 **3 张**，随机选入牌组（独立于 20 张） |
| 回合时限 | **90 秒** |
| 抽牌 | 每回合开始双方各抽 1 张 |

### 1.2 牌组组成

```
牌组 = 20 张 card_pool 卡牌
     + 0–3 张 unit_cards 编制卡（随机选入手牌池，不占20张位）

约束：
  - 同 card_id 最多 3 张
  - 编制卡（unit_card_id）最多 3 张
  - 所有卡必须是玩家已拥有的
```

### 1.3 匹配流程

详见 `module_02 §5.4`。匹配成功后，进入 WebSocket 对战房间。

---

## 2. 出牌阶段

每回合 **90 秒**，流程如下：

### 2.1 回合开始

服务端推送 `turn_start`：
```json
{
  "type": "turn_start",
  "turn": 2,
  "draw_cards": [ "baqian_l3_infantry_001" ],
  "energy": 8,
  "timer": 90
}
```

1. 双方各从牌组抽 1 张（手上满 10 张则放弃抽牌）
2. 国力 +1（上限 12）
3. 90 秒计时器启动

### 2.2 出牌规则

| 操作 | 规则 |
|------|------|
| 出牌 | `card.cost` ≤ 当前剩余国力 |
| 叠加 | 同一车道可放多张，ATK 累加 |
| 撤回 | 可随时从车道撤回手牌（撤回后变未出状态） |
| 隐蔽 | 敌方已放的牌在己方回合**不可见**（只显示"该车道有牌"） |
| 延时 | `timer_extend_request` 限 1 次/回合，消耗 1 国力，+30 秒 |

### 2.3 回合结束

```
条件（任一）：
  - 时间耗尽（90秒到 → 自动 end_turn）
  - 双方均已确认结束
```

倒计时 **10 秒**时服务端推送 `turn_end_warning`。

### 2.4 ATK 加成（累加顺序）

```
1) 科技修正系数（匹配时确定，全场不变，默认 1.0）
2) 同车道卡数加成：
    第 2 张 → +5%
    第 3 张 → +10%
    第 4 张 → +15%
    (更多张不再累加)
3) 编制卡被动效果（按 unit_card.abilities_json 解析）
4) 技能触发效果（use_ability / activate_unit_ability）
```

**最终 ATK 计算**：
```python
def calc_lane_atk(cards_on_lane, tech_modifier=1.0):
    base_atk = sum(c.atk for c in cards_on_lane)
    stack_count = len(cards_on_lane)
    
    # 科技修正
    atk = base_atk * tech_modifier
    
    # 堆叠加成
    if stack_count >= 2:
        atk *= 1.05     # +5%
    if stack_count >= 3:
        atk *= 1.10     # +10%（在 +5% 基础上额外+10%→实际上是 ×1.05×1.10）
    if stack_count >= 4:
        atk *= 1.15     # +15%
    
    # 编制卡被动、技能触发（由 ability_service 处理）
    atk += ability_bonuses(cards_on_lane)
    
    return atk
```

---

## 3. 车道结算

**结算时机**：双方回合结束后，按 Lane 1→2→3→4→5 顺序结算。

### 3.1 每车道独立比较

```python
# 己方 ATK 总和 vs 对方 ATK 总和
result = lane_result(Lane):
    home_atk = calc_lane_atk(home_cards)
    away_atk = calc_lane_atk(away_cards)
    
    if home_atk > away_atk:
        return "home_wins", home_atk, away_atk
    elif home_atk == away_atk:
        if home_cards and away_cards:
            return "stalemate", home_atk, away_atk  # 僵持
        elif not home_cards and not away_cards:
            return "tie", 0, 0  # 双方均空，平局
        elif not home_cards:
            return "away_wins", 0, away_atk  # 己方空
        else:
            return "home_wins", home_atk, 0  # 对方空
    else:
        return "away_wins", home_atk, away_atk
```

### 3.2 结算结果处理

| 结果 | 处理 |
|------|------|
| `home_wins` | 移除双方车道全部卡牌，己方+1分 |
| `away_wins` | 移除双方车道全部卡牌，对方+1分 |
| `stalemate` | 移除双方车道全部卡牌，**下回合该车道重新放牌** |
| `tie` | 双方均空车道，**不下牌不扣分** |

### 3.3 结算推送

服务端为每条车道推送 `lane_result`：
```json
{
  "type": "lane_result",
  "turn": 3,
  "lane": 1,
  "result": "home_wins",
  "atk_a": 120,
  "atk_b": 95
}
```

---

## 4. 胜负条件

### 4.1 即时判定

**每次车道结算后，立即检查**：

```
赢下 3 条车道 → 战斗胜利，推送 battle_end
```

### 4.2 核打击卡直接胜利

若玩家打出的某张卡满足：
- `atk ≥ 80` **且**
- 该卡 `abilities` 包含效果 `"direct_win": true`

→ 该回合结算时**直接胜利**，不等待车道结算。

### 4.3 5 回合强制决胜

```
第 5 回合结算后仍未达到 3 胜：
  → 比较双方所有存活卡牌的 HP 总量
  → HP 总和较高者胜
  → HP 相同 → 平局（双方各+0分）
```

**注意**：HP 只算当前回合结束时车道上**未被移除**的卡牌。

---

## 5. 战斗奖励结算（严格顺序）

### 5.1 结算步骤

```
第 1 步：更新 surrender_count
  └─ 投降方：surrender_count + 1
  └─ 胜方/正常结束时 surrender_count 不变

第 2 步：更新 rank_score
  └─ 按段位表计算变化量
  └─ 调用 rank_service.calculate_rank_change()

第 3 步：派发战斗奖励
  a. 胜方：+5 万无黑元（当日第 1–10 胜有效）
  b. 3 连胜：额外 +15 万
  c. 5 连胜：额外 +30 万
  d. 当日胜场 ≥ 10：只发连胜奖励，停止单胜奖励

第 4 步：写入 daily_tasks
  a. daily_play_1 → progress +1（无论胜负）
  b. daily_play_3 → progress +1（无论胜负）
  c. daily_win_1  → 胜方 progress +1
  d. daily_win_3  → 胜方 progress +1
  e. daily_use_5_countries → 统计本场使用的不同国家 card_id 种数
  f. daily_kill_3_nuclear → 若本场成功摧毁了对方核打击卡（atk≥80 且含 `nuclear` 标签），progress +1

第 5 步：写入 battle_records
  └─ 含完整 battle_data_json（操作序列 + 时间戳 + 哈希）

第 6 步：推送 battle_end
```

### 5.2 battle_end 推送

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

### 5.3 投降惩罚

```python
# 投降方调用逻辑
def apply_surrender(user):
    user.surrender_count += 1
    sc = user.surrender_count
    
    if sc >= 6:
        # 战斗奖励清零，每日任务 daily_win_1 不受影响
        return { "reward_multiplier": 0.0, "message": "投降次数≥6，奖励清零" }
    elif sc >= 3:
        return { "reward_multiplier": 0.5, "message": "投降次数≥3，奖励减半" }
    else:
        return { "reward_multiplier": 1.0, "message": None }
```

> 投降惩罚**不影响** `daily_play_1` 保底 +15 万（只影响战斗奖励的 5 万/连胜金）。

---

## 6. 投降 & 断线处理

### 6.1 主动投降

```mermaid
sequenceDiagram
    客户端->>服务端: { type: "surrender" }
    服务端->>客户端: { type: "surrender_received", from: "player", remaining: 5 }
    服务端-->>对方: { type: "surrender_received", from: "opponent", remaining: 5 }
    Note over 服务端: 5 秒倒计时
    服务端->>双方: { type: "battle_end", result: "surrender", ... }
    服务端->>数据库: surrender_count +1
```

### 6.2 被动断线

```
WebSocket 断开 → 服务端启动 60 秒等待计时器
  → 推送给对方 { type: "opponent_disconnected", remaining: 60 }
  → 60 秒内重连 → 继续战斗
  → 60 秒未重连 → 判负（掉线方 surrend_count 不计入，视为不可抗力）

连续 3 次掉线 → 禁赛 30 分钟
```

### 6.3 投降计数重置

```
每日 0:00 → users.surrender_count 归零
（由 cron 任务或每日首次请求时自动重置）
```

---

## 7. 防作弊体系

### 7.1 风险与对策表

| 风险 | 对策 |
|------|------|
| 客户端篡改 ATK/HP | **服务端校验**：出牌时校验 cost/牌组/国力/车道状态，所有属性以服务端为准 |
| 重放攻击 | `battle_data_json` 含**时间戳**和**操作序列哈希**，每次结算验证哈希链 |
| 异常出牌 | 单回合出牌 > 10 张 / 同 1 秒多次操作 → 标记可疑 → 人工审查 |
| WebSocket 劫持 | token 放 query string，服务端验证签名和有效期；每次 wss 消息包含递增 seq 防止重放 |
| 购买重放 | `order_id` 幂等扣款，相同 order_id 只扣一次款 |
| 脚本机器人 | 匹配间隔 > 15 秒 / 回合操作人类节奏检测（非强制，仅标记） |

### 7.2 数据一致性保障

```python
# battle_data_json 包含操作历史，每次写入带有 SHA256 哈希链
{
  "battle_id": "BT_20260723_001",
  "actions": [
    { "seq": 1, "ts": "2026-07-23T12:20:01Z", "type": "place_card", "card_id": "...", "prev_hash": "0000..." },
    { "seq": 2, "ts": "2026-07-23T12:20:05Z", "type": "place_card", "card_id": "...", "prev_hash": "a1b2..." },
    { "seq": 3, "ts": "2026-07-23T12:20:07Z", "type": "remove_card", "lane": 1, "prev_hash": "c3d4..." }
  ],
  "final_hash": "e5f6..."
}
```

---

## 8. 核心数据结构与伪代码

### 8.1 匹配状态机

```
enum MatchState:
    IDLE         # 未匹配
    SEARCHING    # 匹配中（队列中）
    MATCHED      # 匹配成功（创建 battle_room）
    CANCELING    # 取消中
    IN_BATTLE    # 对战中
    DISCONNECTED # 掉线（60s 等待）
    BANNED       # 禁赛
```

### 8.2 对战房间数据结构

```python
@dataclass
class BattleRoom:
    battle_id: str                # BT_YYYYMMDD_NNN
    player_a_id: int
    player_b_id: int
    deck_a: List[str]             # 20 card_id
    deck_b: List[str]
    formation_a: List[str]        # 0-3 unit_card_id
    formation_b: List[str]
    
    turn: int = 1
    current_player_id: int
    energy: int = 6               # 初始国力
    max_energy: int = 12
    
    lanes: Dict[int, LaneState]   # lane 1-5
    scores: Dict[str, int]        # {player_a: 0, player_b: 0}
    
    timer_end: datetime
    timer_extensions: int = 0     # 本回合已用延时次数
    action_history: List[ActionRecord]
    action_hash_chain: str
    
    tech_modifier_a: float = 1.0
    tech_modifier_b: float = 1.0
    
    status: str = "playing"       # playing / finished / disconnected
    
@dataclass
class LaneState:
    cards_a: List[CardInstance]
    cards_b: List[CardInstance]
    result: Optional[str]         # "home_wins" / "away_wins" / "stalemate" / "tie"
    resolved_at: Optional[datetime]
```

### 8.3 战斗引擎主循环

```python
class BattleEngine:
    def __init__(self, room: BattleRoom, ws_a, ws_b):
        self.room = room
        self.ws_a = ws_a
        self.ws_b = ws_b
        self.start_timer()
    
    def start_timer(self):
        """启动 90 秒回合计时器"""
        self.room.timer_end = now() + 90s
    
    def on_place_card(self, player_id, lane, card_id):
        """出牌"""
        # 1. 验证是当前玩家回合
        assert player_id == self.room.current_player_id
        
        # 2. 验证 card 在手牌中
        # 3. 验证 cost ≤ 剩余国力
        # 4. 验证 card 在玩家牌组中
        # 5. 加到 lane 上
        lane_state = self.room.lanes[lane]
        lane_state.add_card(player_id, card_id)
        
        # 6. 记录操作
        self.record_action("place_card", ...)
    
    def on_turn_end(self):
        """回合结束 → 车道结算"""
        for lane_id in 1..5:
            home_atk = calc_lane_atk(self.room.lanes[lane_id].cards_a, self.room.tech_modifier_a)
            away_atk = calc_lane_atk(self.room.lanes[lane_id].cards_b, self.room.tech_modifier_b)
            result = resolve_lane(lane_id, home_atk, away_atk)
            
            # 推送 lane_result
            self.broadcast({"type": "lane_result", "lane": lane_id, "result": result, ...})
            
            # 更新分数
            if result == "home_wins":  self.room.scores.player_a += 1
            if result == "away_wins":  self.room.scores.player_b += 1
            
            # 移除已结算的牌
            if result != "tie":
                self.room.lanes[lane_id].clear()
        
        # 检查胜负
        if self.check_winner():
            return
        
        # 5回合强制决胜
        if self.room.turn >= 5:
            self.tiebreak_by_hp()
            return
        
        # 进入下一回合
        self.start_next_turn()
    
    def check_winner(self):
        """即时胜负判定"""
        if self.room.scores.player_a >= 3:
            self.end_battle(winner="a")
            return True
        if self.room.scores.player_b >= 3:
            self.end_battle(winner="b")
            return True
        
        # 核打击卡检查（在结算过程中已处理）
        return False
    
    def tiebreak_by_hp(self):
        """5回合后按HP总量决胜"""
        hp_a = sum(card.hp for lane in self.room.lanes for card in lane.cards_a)
        hp_b = sum(card.hp for lane in self.room.lanes for card in lane.cards_b)
        
        if hp_a > hp_b:
            self.end_battle("a", reason="hp_tiebreak")
        elif hp_b > hp_a:
            self.end_battle("b", reason="hp_tiebreak")
        else:
            self.end_battle("draw", reason="hp_tie")
    
    def end_battle(self, winner, reason="normal"):
        """战斗结束"""
        # 计算奖励、写入数据库、推送 battle_end
        rewards = self.calculate_rewards()
        self.write_battle_record()
        self.broadcast({"type": "battle_end", "winner_id": ..., "rewards": rewards})
```

---

## 9. 投降惩罚 & 战斗奖励积分（完整实现）

### 9.1 战斗奖励函数

```python
def grant_battle_rewards(user, is_winner, win_streak):
    """发放战斗奖励（含投降惩罚）"""
    # 0. 获取投降惩罚因子
    sc = user.surrender_count
    if sc >= 6:
        multiplier = 0.0
    elif sc >= 3:
        multiplier = 0.5
    else:
        multiplier = 1.0
    
    # 1. 每日战斗计数检查
    if user.daily_battle_count >= 10:
        # 超过10胜 → 只发连胜奖励
        base_win = 0
    else:
        base_win = 50000 if is_winner else 0
    
    # 2. 连胜奖励（不受每日10胜限制）
    streak_bonus = 0
    if is_winner:
        if win_streak >= 5:
            streak_bonus = 300000
        elif win_streak >= 3:
            streak_bonus = 150000
    
    # 3. 应用投降惩罚
    total = int((base_win + streak_bonus) * multiplier)
    
    # 4. 硬上限检查
    if user.game_balance >= HARD_CAP:
        total = 0   # 不发放，提示去购买卡包
    
    # 5. 更新余额
    user.game_balance = min(user.game_balance + total, HARD_CAP)
    if user.game_balance >= SOFT_CAP:
        notify_user(user, "国库接近满仓")
    
    return {
        "win": base_win,
        "streak": streak_bonus,
        "total_after_penalty": total,
        "multiplier": multiplier,
        "daily_battle_left": max(0, 10 - user.daily_battle_count)
    }
```

### 9.2 weekly/season 结算

**周结算**（每周日 24:00 cron）：
```python
def weekly_settlement(user, weekly_wins, weekly_loses):
    total = 0
    if weekly_wins >= 25:
        total += 2_000_000       # +200万
    elif weekly_wins >= 10:
        total += 500_000         # +50万
    
    win_rate = weekly_wins / (weekly_wins + weekly_loses) if (weekly_wins + weekly_loses) > 0 else 0
    if win_rate >= 0.60:
        total += 1_000_000       # +100万
    
    user.game_balance = min(user.game_balance + total, HARD_CAP)
```

**赛季结算**（每月底 cron）：
```python
SEASON_REWARDS = {
    "尉官": 1_000_000,     # +100万
    "校官": 3_000_000,     # +300万
    "将官": 10_000_000,    # +1000万
    "统帅": 30_000_000,    # +3000万
}
```

---

## 10. 对战日志与回放

### 10.1 battle_records 表写入

```sql
INSERT INTO battle_records (
    user_id, opponent_id, user_deck_id, result,
    score_change, rank_before, rank_after,
    lines_won, duration_sec, played_at,
    battle_data_json
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?);
```

`battle_data_json` 包含完整对战日志（含操作序列哈希链），供回放和反作弊审查。

### 10.2 `daily_battle_date` 重置

应用层在每次对战前检查：
```python
def check_daily_reset(user):
    today = datetime.now().strftime("%Y-%m-%d")
    if user.daily_battle_date != today:
        user.daily_battle_count = 0
        user.surrender_count = 0
        user.daily_battle_date = today
```

---

## 附：对战状态机总图

```
                  ┌──────────┐
                  │  IDLE    │
                  └────┬─────┘
                       │ POST /api/match/enter
                       ▼
                  ┌──────────┐
                  │ SEARCHING│◄── 2s 轮询 GET /api/match/status
                  └────┬─────┘
                       │ 匹配成功
                       ▼
              ┌──────────────────┐
         ┌────│    MATCHED       │──── wss 连接
         │    └────────┬─────────┘
         │             │ turn_start
         │             ▼
         │    ┌──────────────────┐
         │    │   PLAYER_TURN    │◄── 90s 计时器
         │    │  （出牌/撤回/    │
         │    │   技能/延时）     │
         │    └────────┬─────────┘
         │             │ 双方 end_turn / 超时
         │             ▼
         │    ┌──────────────────┐
         │    │  LANE_RESOLVE    │──→ lane_result × 5
         │    └────────┬─────────┘
         │             │
         │     ┌───────┴────────┐
         │     ▼                ▼
         │  得分≥3         得分<3
         │     │                │
         │     ▼                ▼
         │  ┌────────┐   ┌──────────┐
         │  │  WIN   │   │ NEXT_TURN│──→ turn+1, energy+1, 抽1
         │  │  /LOSE │   │          │
         │  └────────┘   └──────────┘
         │  battle_end         │
         │     │               └──→ 回到 PLAYER_TURN
         │     │               （5回合后走HP决胜）
         │     ▼
         │  ┌──────────┐
         │  │  IDLE    │
         │  └──────────┘
         │
         │  断线分支：
         └──── DISCONNECTED ── 60s 重连 → IN_BATTLE
                              └── 60s 未重连 → battle_end (lose)
                              └── 连续3次 → BANNED (30min)
```

---

**文档版本**: v3.0  
**最后更新**: 2026-07-23  
**基于**: 第三批开发提示词 + module_01_database v2.0
