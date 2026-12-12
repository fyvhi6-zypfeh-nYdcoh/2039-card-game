# M4-A 卡包分级交付报告

> 日期：2026-09-05
> 模块：M4-A 卡包分级商城（6 档卡包 + 概率 + 限购 + 保底 + 幂等扣款）

## 一、交付目标

按 `M4_A_卡包分级提示词.md` + `M4_AE_工程师转发说明.md` 实现 6 档分级卡包商城后端闭环：
- 6 档卡包（L1 基础 50 万 ~ L6 终极 2000 万无黑元）
- 概率配置（整数百分比）
- 每日限购 + 每周限购
- 保底（L5 20 包必 L8、L6 5 包必 L8）
- 幂等扣款（order_id 去重）
- 卡池范围（L1-L4 本国+附庸 / L5-L6 全 21 国）

## 二、关键决策落地（对齐决策 1~7）

| 决策 | 落地结果 |
|------|---------|
| 决策 2：卡池全等级常驻 | `game/db/card_pool.py` 生成 **21 国 × 12 兵种 × L1-L8 = 2016 张**，无 tier 硬封顶 |
| 决策 3：tier 由主站研发反算 | 卡池不再硬编码 tier 封顶，`card_pool.py` 全等级生成 |
| 决策 4：国家 21 个 | `game/db/countries.py` 权威 21 国清单；**删拿加 T4(ID 20)**；**29 冈比亚→埃及和冈比亚（附庸 18）** |
| 决策 6：6 档卡包 | `game/pack/pack_config.py` 完整 6 档 + 概率 + 每包张数 |
| 决策 7（卡图，M4-E 范围） | 本次不动卡图，M4-E 另做 |

## 三、文件清单

### 新增
- `game/db/countries.py` — 21 国权威常量（主国/附庸/阵营/目录名映射）
- `game/db/card_pool.py` — 2016 张卡池生成器（ATK=L×12, HP=L×8 固定）
- `game/db/m4a_packs.sql` — 7 张表 schema（5 卡包表 + 余额表 + 幂等订单表）
- `game/economy.py` — 余额扣款/入账模块（game_user_balance）
- `game/pack/__init__.py`、`game/pack/pack_config.py`、`game/pack/pack_opener.py`、`game/pack/pack_routes.py`
- `game/tests/test_packs.py` — 23 例测试

### 修改
- `game/db/seed.py` — 主国 13→12（删 20）、VASSAL_OF[29]=18、COUNTRIES 剔 20 且 29 改名
- `game/db/__init__.py` — init_db() 合并执行 m4a_packs.sql
- `m1_demo/app.py` — 注册 pack_bp 蓝图（/api/pack/*）
- `game/tests/test_sync.py` — 旧 24 国断言同步为 21 国（test_12_main / test_21_countries_in_seed）

## 四、API

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/pack/tiers` | GET | 返回 6 档卡包配置 |
| `/api/pack/buy` | POST | 购买并开包 `{tier_id, order_id?}` |
| `/api/pack/history` | GET | 最近 20 条开包记录 |

鉴权：session 或 Bearer JWT（与 M3-D 一致），错误码 400（无效档）/403（限购/余额不足）/401（未登录）。

## 五、测试结果

- `game/tests/test_packs.py`：**23 passed**
- 全量回归 `game/tests/ + m1_demo/tests/`：**130 passed**（原 107 + 新增 23）
- 验收要求 ≥120 passed ✅

覆盖：6 档配置 / 扣款 / 幂等 / 每日+每周限购 / 概率分布 / 保底（L5 20包、L6 必 L8）/ 历史上限 / 主国+附庸卡池 / 全 21 国卡池 / 余额不足 403 / 无效档 400。

## 六、实现细节

1. **卡池内存常驻**：2016 张在模块加载时生成并缓存 `CARD_POOL`，过滤走 `(country_id, level)` 索引，避免每包查 DB。
2. **幂等锚点**：`game_pack_order` 表以 order_id 为主键，重复提交直接返回原结果（不重复扣款）。
3. **保底语义**：开包前 `pity+1 >= guarantee_count` 时，本包第一张强制 L8；出 L8 后 pity 重置 0，否则 +1。
4. **余额表独立**：game.db 原无余额表，新增 `game_user_balance`（默认 1000 亿，对齐 M1 players.balance）。
5. **卡池范围**：`get_card_countries()` 2026-09-05 起全部 21 国均为主国、无附庸，故 L1-L4 = 本国 only、L5-L6 = 全 21 国。

## 七、已知边界（非阻塞）

- 主站扣款接口：提示词标注 TODO，当前阶段从 game_user_balance 本地扣（与 M1 一致）。
- 兵种 Cost 为 PLACEHOLDER（CATEGORY_COST_MOD），待 playtest 调参。
- 卡图（M4-E）未做，前端 CardMini 仍用 M4 占位图。
- 前端 6 档 Tab + 开包动画尚未铺建（后端 API 已就绪，前端下一批）。

## 八、验收 Checklist 对照

- [x] test_packs.py ≥14 例全过（实际 23 例）
- [x] pytest total ≥120 passed（实际 130）
- [x] GET /api/pack/tiers 返回 6 档
- [x] POST /api/pack/buy 可买全 6 档
- [x] L1 概率分布 L1+L2≈100%（test_L1_distribution，误差 <2.5%）
- [x] L6 每包必出 L8（概率 {8:100}）
- [x] 每日限购生效（L1 第 11 次、L6 第 2 次 403）
- [x] L5 20 包保底必 L8（pity 注入验证）
- [x] 开包历史 20 条
- [x] 幂等扣款（同 order_id 只扣一次）
- [x] 余额不足 403 / 无效档 400
