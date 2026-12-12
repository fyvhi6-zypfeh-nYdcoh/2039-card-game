# 2026-07-03：记忆系统启用

## Promoted From Short-Term Memory (2026-07-27)

- 12:11 - 卡牌游戏开发文档: 为「2039：军科时代」网页卡牌对战游戏生成了7个模块的完整开发文档：数据库设计、API接口、卡牌算法、战斗逻辑、前端架构、部署方案、里程碑规划，总计约187KB; 用户是Python全栈工程师，在开发「2039：军科时代」卡牌对战游戏，使用Flask+Vue 3+SQLite+Socket.IO技术栈，TNO冷战军政风格
- 14:26 - 卡牌游戏经济系统设计: 第2点属性公式修正：ATK=L×12, HP=L×8，去掉±随机，同卡名同科技等级数值必须固定; 第9点经济单位修正：purchase_orders.amount单位为无黑元，范围0~100亿；卡包价格L1-L8从50万到2亿; 需要补充 user_unit_cards 表（编制卡专用）和 sync_log 加 status/error_msg 字段; 每日任务方案A修正：玩家余额上限从100亿改为1000亿（game_balance CHECK 0~100000000000）
- 14:26 - 卡牌游戏经济系统设计: 每日任务奖励确定为万级单位（日上限60万），附详细数额; 补充主要收入来源：战斗奖励（每胜/连胜）、周结算、赛季结算; 用户确认后发第三批：API + 对战逻辑 + 主站对接

## 当前项目与关注

- 「2039：军科时代」M1 demo 已完成端到端验证，5/5胜利通关
- M2.5 验收通过（92 passed），验证了 12 类 ATK 倍率加载、JWT 认证三态等核心逻辑
- M3 推进中：需先摸底主站 DB 结构后再按模块施工

## 经验与决策

- 认证方式从 Flask session cookie 迁移到 Bearer token
- Flask 3.x db.execute().fetchone() 返回 cursor 而非 row，需注意取值方式

## Promoted From Short-Term Memory (2026-07-30)

- 当前状态（22:15）: `app.py` 已修正：login 本地 token / buy_pack 本地扣款 / get_db 设 row_factory; mock 相关残留：`sync_player_balance`、`deduct_on_mock`、`sync` 路由里的 requests 调用仍在（但有 try/except）; **pending**: 重启 demo 服务后验证 buy_pack（开包写卡到 DB）+ 完整5局战斗流程; **pending**: pytest_report.html、1000局 stats.json、demo 5局录屏
- 关键配置: Demo 服务端口：5001（Flask，单页 Jinja2 模板）; Mock 主站端口：5000（5条API路由）; 起始余额：100B 无黑元; R1卡包定价：50万 → 100B 可买 200,000 包

## Promoted From Short-Term Memory (2026-07-31)

- 剩余待完成（需要正常写文件权限后继续）: **清理 DB** → `DELETE FROM players; DELETE FROM battle_log` → 重启 demo 服务（5001）; **运行端到端测试**：login → sync → buy_pack ×3（验证扣款 + 写卡）→ update_deck → start_battle → 5回合 → result; **生成交付物**：; `stats.json`（1000局完整分布，含 naive vs naive 基线对比）
- 时间线: **19:15** — 收到 summary，之前已生成7个模块（226KB），M1 demo 目录含 core_modules + flask_demo; **19:16-20:51** — 修复 sim_battle（1000局 greedy 84.1% vs naive 15.9%）、mock_main_station（游标泄漏修复）、coverage 42%/51 passed; **21:32** — 系统触发 memory flush; **21:32~22:15** — 调试 demo_driver 端到端流程
- 已发现并修复的问题: **requests 在 -c 短命令中挂死** → 改用文件写入 + python3 直接执行脚本; **POST /login 返回 500** → 根因：`UNIQUE constraint failed: players.username`（hash碰撞不同 username 到同一 user_id）; **修复**：`user_id = hash(username) % 1_000_000`（原为 `hash(token)`每次不同）; **`_trigger_task` 中 `player` 是 tuple 而非 sqlite3.Row** → `get_db()` set `row_factory = sqlite3.Row`
- 已发现并修复的问题: **`deduct_on_mock` 调用 mock (5000) 网络不通导致 buy_pack 失败** → demo 模式跳过 mock 调用，本地扣余额; **`player.get("pity_counter", 0)` 不能用 `sqlite3.Row` 上** → 改为 `player["pity_counter"]`
- 下一步计划: 固定 `app.py` 里所有 mock 调用为 timeout=2 并捕异常，确保不阻塞; 重启 demo 服务 → 运行端到端 driver → 验证 buy_pack 写卡; 成功后再走战斗全流程; 生成 pytest_report.html + 1000局 stats.json + 录屏
- 已确认就绪: `app.py` 所有修复已完成：`get_db()` 设 `row_factory=sqlite3.Row`、`buy_pack` 本地扣款、login 用 hash(username) 稳定 user_id、所有 mock 调用包 `_safe_mock_get/_safe_mock_post` 带 1s timeout; `_trigger_task` 可用，`player["task_state"]` 不再报 TypeError; `tasks.py` 定义了 4 个任务（login/battle_win/battle_complete/country_used），每日收益封顶 50万; `mock_main_station.py` 使用 Flask `teardown_appcontext` 管理连接，5 条路由（verify_token/game_data/balance/deduct/units），无游标泄漏
- 阻塞点: **`requests` POST 到 localhost:5000 在 Windows 上挂死** — 所有 HTTP 调用到 mock 主站均无响应（GET 正常但 POST 挂起）; `app.py` 已绕过此问题：所有 mock 调用用 `_safe_mock_post` + `timeout=1` 并捕异常，fallback 本地逻辑; 但 Flask test client 和 `-c` 短命令都遇到 stdout/stderr 编码阻塞
- 剩余待完成（需要正常写文件权限后继续）: `pytest_report.html`（当前 51 passed / coverage 42%）; demo 5局录屏（屏幕录制或 gif）; **写 artifact**：`m1_demo_e2e_20260726.md`
- 核心问题诊断与修复: **Session cookie 不持久** — Flask 3.x `SecureCookieSession` 在 test_client 中不落 cookie，根本原因是 `_get_serializer` 方法在 Flask 3.1 中已移除; **修复方案**：将所有 REST API 从 Flask `session`（cookie）改为 **Bearer token** 认证，`/api/login` 返回 token，后续请求通过 `Authorization: Bearer <token>` 头部鉴权，token → DB lookup → user_id; **Flask 3.x `db.execute()` bug** — `db.execute("SELECT...").fetchone()` 返回 cursor 而非 row；必须用 `db.execute("SELECT...").fetchone()` 取值后再访问字段（之前错误地用 `db.execute()...fetchone()["field"]`）; **路由修正** — `app.py` 只有 Jinja2 模板路由（`/login`, `/buy_pack`, `/start_battle`, `/play_round`），无 REST API；新增了 7 个 JSON REST API 端点
- 交付物: `stats.json` (1.7KB) — 含 sim_battle 1000局数据 + e2e 5局结果; `pytest_report.html` (63KB) — 51 passed, 0 failed; `e2e_demo.py` — 可重复运行的端到端测试脚本

## Promoted From Short-Term Memory (2026-08-01)

- 文件清单: economy.py 814B 经济系统 mock_main_station.py 6.9KB 主站 mock API rank.py 1.9KB 段位（新兵/尉官） sim_battle.py 8.2KB AI 模拟战 1000局
- 新增 REST API（app.py, Bearer token auth）: | 端点 | 方法 | 说明 | |------|------|------| | `/api/login` | POST | 登录，返回 `{token, user_id, username}` | | `/api/cards` | GET | 获取玩家卡池 |
- 新增 REST API（app.py, Bearer token auth）: | `/api/deck` | GET/POST | 获取/设置编队 | | `/api/pack/buy` | POST | 购买卡包 | | `/api/battle/start` | POST | 开始战斗 | | `/api/battle/round` | POST | 执行一回合 `{action: "attack"|"surrender"}` |
- 新增 REST API（app.py, Bearer token auth）: | `/api/battle/result` | GET | 获取战斗结果 |
- E2E Demo 结果（e2e_demo.py）: **5/5 wins** ✓; 购买 3 包卡（-1,500,000 无黑元），抽 15 张; 使用 L8 L7 高攻编队（top ATK=102），一回合 KO AI; rank_score: 500 → 600，奖励 80,000/场
- E2E Demo 结果（e2e_demo.py）: battle_log 记录 5 条
- 已知问题: sim_battle 中车道 2/3/4 AI 策略吸引力不足（lane_win_distribution: 8.6%/10.6%/18.7%）; greedy AI 胜率 84.1% vs naive 15.9%（top20 ATK 编队 vs 随机排序编队）; avg_turns=1.0（简化引擎为单轮结算，非多回合）
- 文件清单: m1_demo/ app.py 28KB Flask+Jinja2 + 新增 REST API battle_engine.py 3.5KB 战斗引擎 card_pool.py 4.2KB 212张卡牌
- 关键配置: 卡池：192张（generate_baqian_pool seed=42）; 卡牌属性：ATK=L×12 / HP=L×8，科技修正×1.40/1.20; 段位：仅新兵/尉官（M1最小规格）

## Promoted From Short-Term Memory (2026-08-02)

- 17:43 - M2.5验收与后续规划: M2.5 验收通过，ATK 倍率加载 12 类通过，92 passed 覆盖逻辑分支; 验证了 JWT 401/403/200 三态、加法叠加 [10,5]→1.15、Tier 反算 4 国、effect_value 整数百分比、战斗中不回查主站、game_atk_multiplier 预计算、_effective_atk 零侵入接入 battle_engine; 92 passed 虽全通过，但未覆盖主站 e2e；national_tech 用 game seed 兜底，tech_addons 写死空（注释「主站未上线」）; 未来 sync_profile.py 改主站直连切换任务：national_tech 从主库 national_tech 表查询，tech_addons 从 tech_addons + tech_addon_research 联表查询
- 17:43 - M2.5验收与后续规划: 切换触发条件：打开 C:/Users/xiaob/Desktop/办公/2039_First_International/database/main.db 执行 SELECT * FROM tech_addons LIMIT 1 能拿到行即切，切之前继续用 seed; M3 提示词在桌面，需先摸底现有 DB 结构再按模块施工
- 文件清单: stats.json 1.7KB 数据报告 pytest_report.html 63KB 测试报告
- 文件清单: surrender.py 624B 投降惩罚 tasks.py 2.3KB 每日任务 tests/ 51个测试用例 e2e_demo.py 4.5KB 端到端测试脚本

## Promoted From Short-Term Memory (2026-09-12)

- 17:32 - 图片批量生成: 曾讨论用豆包(火山方舟API)批量生成252张图片，可用已有252条prompt的CSV; 改用本地qclaw-generate-image生图能力批量生成252张L8金卡; 完成现有图片完整性与损坏筛查，生成了筛选报告

## 2026-10-23 v2 大改（核心系统级重构）

用户要求四项大改，已在 `game/core/` 落地全新核心，旧代码（game/db/card_pool.py、m1_demo/*）保留但停用：

- **稀有度改四级**：精英1/特殊2/优秀3/普通4（同名卡上限）。去掉研发科技树 L1-L8，改为**权重 1.0~5.0**
- **每权重配额**：主国 1/2/3/4=10 张（5 权重共 50）；盟国每权重 5 张（共 25，0:5:8:12）；副国每权重 3 张（共 15，0:0:7:8，数值预算 +2 更强）
- **国家三分类**：主国 6（白迁/无黑/拿加/大累/伊希维亚及爱尔兰/末国）、盟国 7（德意志/丹北/意大利/冈比亚/埃及/波兰/南斯拉夫）、副国 24（剩下的所有国家）
- **卡组**：1 主国 + 最多 2 个其他国家；主国≥20 / 盟国≤15 / 副国≤5，合计 40 张 + 总部 1 张
- **研发点**：战雷式按主国累计，阈值 0/600/2200/6000/15000 解锁权重 1.0~5.0 卡包；收藏机制对齐 KARDS（副本、重复分解、合成）
- **战斗改 KARDS 化**：三线各 5 格、总部 20 防、指挥点上限 12、部署只进支援阵线、前线唯一控制、反击伤害=被攻击方攻击力；关键词实现了闪击/奋战/守护/烟幕/伏击/亡计/重甲/冲击/动员/部署
- **新增★直升机**：只能打相邻阵线 + 攻击不受反击 + 与轰炸机不同「被攻击时仍造成反击」

文件：`game/core/{rules,countries,cardpool,deck,battle,ai,progression}.py`、`game/core/tests/test_v2.py`（19/19 通过）、`data/cards_v2.json`（841 张）、`v2_server.py`（Flask，端口 5210）、`v2_web/`（单页前端）、`2039_v2_大改说明_20261023.md`

验证：80 局 AI 对战 0 超时，平均 17.4 回合（先手37/后手43）；自动构筑平均费用 3.6，6/6 合法。
注意：本机 Flask 只有系统 Python 3.12 有（托管 3.13 没有），启动用 `C:/Users/xiaob/AppData/Local/Programs/Python/Python312/python.exe v2_server.py`。测试 urllib 需 `ProxyHandler({})` 绕过代理否则 502。

## 2026-10-25 卡牌数值改「手感表」（不再套公式）

用户明确：卡牌数值不一定有公式，更多要的是**那种感觉**。已改造：

- `game/core/vanilla.py`：新增 `STAT_TABLE`（类型 × 1~10 费 → 攻/防，逐格手写）+ `ALT_TABLE`（同费备选身材，28% 概率）+ 兜底 `_fallback_stats`。`vanilla_stats(ut, cost, rng)` 查表优先
- 锚点（格式 = 部署费/行动费/攻/防，来自 KARDS 实测）：1/1/2/2（1 费 2/2）、1/0/1/2（德国第一步兵团 1 费行动 0 的 1/2）、3/1/3/6（第 980 国民掷弹兵团，wiki 称「标准 3 费步兵白板身材」）、4/1/6/7（4 费 6/7，白板取 5/7 收 1 攻避免追平精英）
- 步兵手感：1费1/2、2费2/3、3费3/6、4费5/7、5费5/8、6费6/10、7费7/12、8费8/13、9费9/15、10费10/16（最厚、偏防御、3 费起跳档变肉）
- `cardclass.py` 新增 `KEYWORD_VALUE` / `EFFECT_DISCOUNT` / `KEYWORD_DISCOUNT_MUL`：非白板卡数值 = 白板表当标尺 + rarity_bonus + 国家等级加成 − 词条/效果折价（词条只折一半，KARDS 里高稀有度卡是「数值更高且还带词条」）
- `cardpool._make_unit` 顺序改为「先抽词条与效果 → 再折算身材」；普通卡若没抽到任何词条/效果，直接转白板（避免出现「没词条却比白板壮」的卡）
- 白板占比提升：141 张（原 109），60% 在 4 费及以下；`VANILLA_RATE` 调为 {1.0:0.85, 2.0:0.80, 3.0:0.70, 4.0:0.50, 5.0:0.34}

验证：test_vanilla 52/52、test_v2 19/19、test_effects 26/26、test_slots_packs 45/45；新增 `game/core/tests/test_ai_regression.py`，80 局 0 超时、先手 44/后手 36、平均 22.0 回合（白板变肉导致对局变长，属预期）。
文档已刷新：`2039_白板单位基准表_20261024.md`、`2039_完整卡牌列表_20261024.md`、`v2_web/cards.html`、`data/cards_v2.csv`。

### 修正（同日）：4 费白板步兵 = 6/7，烟幕只值 1 点身材
- 玩家黑话读法（萌娘百科 KARDS 词条）：**费用 + 行动费（标准值省略）+ 攻 + 防 + 关键词**。
  「466 烟幕」= 第 104 步兵团 = 4 费、行动 1、6/6、烟幕（美国，Basic）。
  同理：「1/1/2/2」=1 费行动 1 的 2/2；「1/0/1/2」=1 费行动 0 的 1/2；「3/1/3/6」=3 费 3/6（第 980 国民掷弹兵团）。
- 由此反推：4 费白板步兵 **6/7**（总 13），烟幕词条折价 **1.0**（不是 1.5）。
- `STAT_TABLE[infantry]` 现为：1费1/2、2费2/3、3费3/6、4费6/7、5费6/9、6费6/10、7费7/12、8费8/13、9费9/15、10费10/16；4 费备选身材 5/8。
- 全量测试 52/19/26/45 通过；80 局回归 0 超时、平均 21.5 回合、先手 43 / 后手 37。

### 修正（同日）：白板封顶 4 费
- 用户口径：KARDS 里**最高费的白板就是 4 费**；5 费及以上的单位一律带关键词或效果（越贵的牌越必须有「说法」）。
- `vanilla.py` 新增 `MAX_VANILLA_COST = 4`；`STAT_TABLE` 1~4 费为真实白板产出，5~10 费降级为「带词条卡的身材标尺」。
- `VANILLA_RATE` 改为 {1.0:0.88, 2.0:0.82, 3.0:0.75, 4.0:0.0, 5.0:0.0}（W4/W5 费用表 5 费起，天然不出白板）。
- `cardpool._make_unit`：`can_vanilla = cost <= V.MAX_VANILLA_COST`；新增 `_force_keyword()`——高费普通卡若既没抽到词条也没抽到效果，强制补一个关键词（不允许高价裸卡）。
- 结果：白板 141 → **78 张**，全部 ≤4 费（1费14/2费32/3费17/4费15）；5 费以上单位 213 张，裸卡 0；普通单位里白板占比 51%。
- 测试：`test_pool_has_vanilla` 的「≥80 张」改为「占普通单位 ≥45%」；新增 `test_vanilla_cost_cap`（白板 ≤4 费 + 5 费以上必有词条/效果）。55/55 通过；80 局回归 0 超时、平均 21.2 回合、先手 47 / 后手 33。

### 新增：Excel 版卡牌列表（桌面）
- 脚本 `scripts/gen_cardlist_xlsx.py`（openpyxl），输出到 `%USERPROFILE%\Desktop\2039_v2_完整卡牌列表.xlsx`。
- openpyxl 两个解释器都没有，**须用 `py -3.12`** 运行（已装在系统 Python 3.12）。
- 6 个 Sheet：①总览（规则+分布统计+六主国KARDS参照）②卡牌总表（656 行，冻结C2+自动筛选）③白板单位（78 行）④身材基准表（类型×费用+7 个锚点）⑤国家统计（24 国 × 稀有度 × 合计/白板）⑥稀有度规则（同名上限/卡包出率/权重配比/卡包规则）。
- 注意 rules 里货币常量是 `CURRENCY_NAME`（不是 currency_name）；`MAIN_PER_WEIGHT` 按稀有度（每权重精英1/特殊2/优秀3/普通4=10张），而 `ALLY_PER_WEIGHT`/`MINOR_PER_WEIGHT` 按权重档，两者结构不同。
- **排序规则（用户要求）**：②卡牌总表按**稀有度由高到低**（精英→特殊→优秀→普通），同稀有度内按 种类→国家→部署费→卡名；稀有度分段处加米金色粗分隔线。③白板单位按部署费排。
- 生成脚本内置完整性自检：明细表行数必须等于卡池数、ID 必须唯一，否则抛 `完整性校验失败` 而不写出半成品文件。

- **工作表顺序（用户要求）**：逐张明细必须排在最前，统计页放最后。现为 ①卡牌总表（全部，656 行）→ ②白板单位（78）→ ③身材基准表 → ④国家统计 → ⑤稀有度规则 → ⑥总览统计；脚本里设 `wb.active = 0` 保证打开即落在明细页。
- 目标 xlsx 被 Excel 占用时脚本会自动改写到带时间戳的备用文件名，不再抛 PermissionError。
- 重建流程：先删除桌面旧 xlsx（沙箱禁用回收站 COM/Add-Type，故改用「先备份到 backups/ 再 Remove-Item」），再跑脚本重建。

## 2026-10-26 白迁 5 张手工精英卡 + 光环系统

- `effects.py` 新增**光环（aura）**：`aura_of_unit(b, u)` 汇总场上所有单位的光环对 u 的作用，返回 `{atk, hp, keywords, damage_bonus}`；`describe_aura()` 生成中文文案。支持 `filter`（按 unit_type / atk 条件）。
- `battle.py`：Unit 持 `battle` 引用；`eff_atk` = 本体 + 光环；`has()` 合并光环关键词；`aura_kws()` 单列光环赋予的关键词；`_combat_damage` 加入 `damage_bonus`；新增 **`attack_kill` 触发器**（攻击消灭目标后触发）；`to_dict` 下发 `aura_keywords` / `aura_text`。
- **修复真 bug**：`deploy()` 从未给过行动点 → 闪击形同虚设（带闪击的单位部署回合也动不了）。已补 `moves_left/attacks_left`。
- `resolve_targets` 支持 `exclude_source`（勒克莱尔「消灭其他所有坦克和步兵」）。
- `cardpool.MANUAL_ELITE_BAQIAN`：白迁 5 张精英卡写死（莫斯克第198师 / AH10 / V-1 密史脱拉 / 勒克莱尔v2 / 大高加索第218师），按权重升序覆盖前 5 个精英槽位，卡对象带 `manual:True`、`aura`、`aura_text`。
- 前端：`v2_web/app.js` 卡面新增光环紫徽标（`.kw-aura` / `.card .aura` / `.card.aura` 描边），选中面板显示「◎ 光环：…」；`styles.css` 加对应样式。
- 新增 `game/core/tests/test_manual_elite.py`（45/45）。全量：vanilla 55 / v2 19 / effects 26 / slots_packs 45 / manual_elite 45 全通过。
- `v2_web/node_modules` 被清掉了，jsdom 需重装（`cd v2_web && npm install jsdom`）。

## 2026-10-26（第二批）界面与账号大改

- **卡名前缀统一为国家简称**：`cardpool._unit_name` 去掉 army/军名修饰（`白迁禁卫军·X` → `白迁·X`）；`vanilla.vanilla_name` 主国番号也加前缀，番号本身已含国名时不再重复（`白迁·白迁猎兵营` 已消除）。手工卡经 `_prefixed()` 同样加前缀。
- **删除测试卡 3K2**：v2_server.py 的 TEST_CARD 定义、卡组注入、bootstrap 下发；前端 chkTest 勾选框与冒烟脚本相关步骤全部移除。
- **「跳费/炸槽」不再是词条**：cardclass 文案改为「获得 N 个指挥点槽：本局你的指挥点上限永久 +N（最高 12），并立即补满至新上限」/「摧毁敌方 N 个指挥点槽：…」；effects/battle 日志与描述同步；前端去掉 ★ 徽标（保留 ramp/brk 边框高亮，检测条件改为「你的指挥点上限永久 +」「摧毁敌方…指挥点槽」）。规则面板注明「只是简称，不是关键词」。
- **游戏中移除「卡牌分类总表 / 完整卡牌列表」入口**（index.html 侧栏两个 <a> 删除；静态文件仍在磁盘）。
- **界面重构**：作战指挥 = 模式选择 + **卡组选择器**（#deckPicker）+ 开始匹配；军械库 = **卡组构筑器**（主国下拉 + 盟/副国网格 + 候选卡池 + 40 张卡组区 + 实时合法性 + 自动填充/清空/保存）+ 我的卡组（编辑/删除）+ 我的收藏。新增 API：`POST /api/decks/delete`、`/api/cards?countries=a,b`。
- **登录/注册**：新增 `#scr-auth` 登录屏；API `POST /api/auth/register|login|logout`、`GET /api/auth/me`；账号存 `data/accounts.json`（sha256+salt），存档按账号隔离 `data/profile_<user>.json`、`data/decks_<user>.json`；预置账号 **马蒂厄 / 2039**（650 张全卡 + 10000 万无黑币）。HUD 加「切换账号」按钮。
- 测试：新增 `game/core/tests/test_manual_wuhei.py`（33/33）。全量 vanilla 55 / v2 19 / effects 26 / slots_packs 45 / manual_elite 45 / manual_wuhei 33；120 局 AI 回归 0 超时、58:62。
- 引擎新增（为无黑卡）：`attack` / `turn_start` / `slot_gain` 触发器、`E.fire_all`、`buff_deck` op、`add_keyword` 带 param、target 的 `line` 过滤（front/support/enemy_support）、光环 `hq_floor` + `hq_floor_when`、`Battle.player_gain_slot`、`Battle.hq_floor`；**疲劳伤害无视总部保护**（防永久僵局）。

## 2026-10-26（第三批）无黑 3 张手工银卡（特殊稀有度）

- `cardpool.MANUAL_SPECIAL_WUHEI`：无黑·为了自由（1k 指令：使一个友方单位 +1/+1 并抽 1 张）、无黑·第2军需连（3k2 步兵 2/3，slot_gain → 抽 1 张）、无黑·第221工兵连（1k1 步兵 烟幕 1/2，move_front → 该单位 +1 攻击力）。
- 注入机制扩展：`MANUAL_SPECS = [(code, rarity, list), ...]`，`_inject_manual` 按 (国家, 稀有度) 覆盖按权重升序的前 N 个槽位 —— 银卡、铜卡都能这样手抄，不再只支持精英卡。
- 手工卡新增可选字段 `fx_text`：直接指定卡面效果文案，跳过自动描述（"随机友方单位获得 +1/+1" → "使一个友方单位获得 +1/+1。抽一张牌。"）。
- 引擎新增 **`move_front` 触发器**：`battle.move()` 移动成功后 `E.fire_all(pid, "move_front", extra={"moved": u})`；`fire`/`fire_all` 支持 `extra` 附加 ctx；`resolve_targets` 支持 `{"of": "moved"}` / `"moved"`（= 刚移动到前线的单位）；`describe_target` 输出"该单位"。
- `buff`/`debuff` 描述：只加攻击力时输出"+N 攻击力"，不再写 "+1/+0"。
- 测试：`game/core/tests/test_manual_wuhei_silver.py` 30/30（数值、词条、抽牌、move_front 对友方/自身/连续触发/敌方不受益、离场失效、卡面文案）。全量 253 项通过；80 局 AI 回归 0 超时、46:34。
- 运维坑：**同一端口可能残留两个服务端进程同时 LISTENING**，旧进程抢先响应导致接口返回旧卡池。重启前先 `netstat -ano | grep :5210` 找出所有 PID 并 `taskkill //PID <pid> //F`，只保留一个。

## 2026-10-28（第四批）白迁 5 张手工银卡 + 伤害翻倍/强制交战/定向抽牌

- `cardpool.MANUAL_SPECIAL_BAQIAN` + `MANUAL_SPECS` 追加 `("baqian","special",...)`：白迁·V-3阵风战斗机(5k2 战斗机4/5，**damage_mul 2 对总部与陆军**，部署 force_combat 与一个敌方单位战斗)、白迁·第3所(4k 指令，抽至手牌数与敌方相等)、白迁·斩草除根(4k 指令，敌方全体 -2/-2)、白迁·P-1细雨海上巡逻机(1k1 战斗机1/1，部署若我方手牌数不大于敌方则抽一张**指令**)、白迁·共和国号(4k 指令，敌方一单位撤退 + 敌方随机弃 1)。槽位 baqian_w1_special_02/03、w2_special_12/13、w3_special_22。
- **引擎新增能力**：
  - `battle.GROUND_TYPES`（陆军 = 步兵/坦克/火炮/直升机）；单位新增 **`damage_mul`** 字段（卡对象、`cardpool` 手工卡需显式写出，否则不落地）；`_combat_damage` 与打总部分支均乘算（含-not-None 光环加成后乘法）。
  - `Battle.force_combat(pid, unit)`：部署时立即与一个敌方单位交战（`deploy-aggressive` 效果），走正规 `_combat` 含反击。
  - `Battle.draw_kind(pid, n, kind)`：定向抽牌（抽第 1 张指定种类，P-1 用）。
  - `effects` 新增 op：`fight`（强制交战）、`draw_until`（抽到条件成立，支持 compare 双方手牌数）；`draw` 支持 `of_kind`；`check_cond` 支持 field=`hand_size`、scope=`self_hand`/`enemy_hand` 与 compare=`{scope, adjust}`（如敌方手牌 -1）。
  - 描述层：`describe_step` 补 fight / draw_until / draw_of_kind；`describe_cond` 支持手牌数比较（"我方手牌数不大于敌方"）。
- **踩坑**：手工单位卡的 `damage_mul` 必须写进 `card.update({...})`，只在 spec 里写不会落到卡对象上（测试会抓到）。
- 测试：`game/core/tests/test_manual_baqian_silver.py` **46/46**（伤害翻倍对总部/陆军/对战斗机不翻倍、部署强制交战含反击、第3所补牌到相等、斩草除根群体 -2/-2、P-1 条件成立/不成立两路、共和国号撤退+弃牌、卡面文案）。
- 全量 **299 项通过**：vanilla 55 / v2 19 / effects 26 / slots_packs 45 / manual_elite 45 / manual_wuhei 33 / wuhei_silver 30 / baqian_silver 46；80 局 AI 回归 0 超时。手工卡累计 18 张（无黑 8 + 白迁 10）。
- 产出已刷新：桌面 xlsx(656 行)、`2039_完整卡牌列表_20261024.md`、`data/cards_v2.csv`；服务端 5210 已重启，前端冒烟 0 JS 错误。

## 2026-10-29（第五批）术语「战斗」= 纯互打（硬规则，最终版：只豁免词条与单位类型）

- 用户定调（两次修正后定稿）：**「战斗」只无视双方的【词条】与【单位类型】，一切【效果】照常生效**。它是**结算术语**，不是关键词也不是单位类型（同「跳费/炸槽」：卡面不显示徽标）。
- `battle.Battle.pure_combat(a, d)`（新增）+ `_fight_damage()`：双方**同时**互相造成伤害 —— 先各自扣血再统一判定死亡，不存在「先被打死就打不出手」。
  - 豁免【词条】：伏击不先手、冲击照吃反击、烟幕可被拉入战斗、重甲不减伤、亡计不触发、守护/奋战/闪击不参与；
  - 豁免【单位类型】：火炮 / 轰炸机 / 直升机照吃反击、战斗机拦截无效、邻线限制无效；
  - 【效果】照常：光环伤害加成、`damage_mul` 倍率参与计算；`attack` / `attack_kill` / `death` 脚本照常触发（**亡计是词条所以不触发，death 脚本是效果所以触发** —— 靠 `_destroy(u, ignore_keywords=True)` 区分）；
  - 基础数值 = 当前面板攻击力（含已生效的 +X/-X）。
- `force_combat` 改走 `pure_combat`，不再过 `_combat`（伏击/冲击/反击免疫）流程，也不再「战斗即失去烟幕」。
- `effects` 的 `fight` op：目标筛选去掉 `smokescreen_active` 排除；日志文案统一为「立刻与…战斗」。
- `rules.FIGHT_TERM` + `/api/bootstrap` 的 `fight_term` + `v2_web/app.js` 规则面板 `fightPanel()`。
- 测试 `game/core/tests/test_pure_combat.py` **39/39**。**踩坑**：测试脚手架 `pool()` 必须包含卡组里那张填充卡（f0），否则卡组为空 → 抽牌类断言永远失败。
- 全量 **338 项通过**（299 + 39）；80 局 AI 回归 0 超时、平均 21.4 回合、37:43。服务端 5210 已重启。

## 2026-10-29（第六批）无黑 7 张新银卡（替换原 3 张）

- `cardpool.MANUAL_SPECIAL_WUHEI` 整体替换为 7 张（无黑 special 共 10 槽位，**10 张全部手工**（2026-10-29 更正））：F-35-2036（7k2 战斗机 5/5）、逐楼抵抗（4k 指令）、第20工兵团（1k1 步兵 1/2）、LAV-V2038型防空炮（6k1 火炮 烟幕 3/3）、B-A03（3k3 轰炸机 3/3）、B2-ME（6k3 轰炸机 闪击 7/7）、维护线（3k 指令）。**【更正，重要】**这 7 张是**追加而非替换**：无黑银卡共 10 个槽位，早期定稿 3 张（为了自由 / 第2军需连 / 第221工兵连）+ 本批 7 张 = 10 张手工卡，自动生成的卡被全部挤出。用户原话：「每个主国 10 个银卡，3+7 不就=10 吗，意思是替换你生成的卡」。**以后给新卡一律按「追加到该稀有度槽位」理解，不要删掉已有手工卡。**
- **引擎新增能力**（effects.py + battle.py）：
  - op：`full_heal`（完全修复）、`suppress`（压制，被压制者不能动，拥有者回合结束解除）、`buff_hq`（总部防御力 +N，含上限）、`op_cost`（行动花费增减，下限 0）、`copy_to_deck`（复制单位卡加入指定卡组顶，配合 `of:"killed"`）、`no_hq_attack`（本回合不能打总部）。
  - `fight` op 新增 **`on_kill`** 子步骤（击杀后执行，如「若将其消灭，完全修复本单位」）。
  - `destroy` op 记录 `ctx["last_destroyed"] = {line, slot, owner}`；`resolve_targets` 新增 `{"of":"adjacent_last_destroyed"}` 取相邻单位。
  - 新触发器 **`ally_deploy`**：`battle.deploy()` 末尾 `E.fire_all(pid,"ally_deploy", extra={"deployed": u})`；`_candidates` 支持 scope `deployed`（条件可写 `{"scope":"deployed","field":"op_cost","op":">=","value":3}`）。
  - 脚本级标记 **`once_per_turn`**：`fire()` 用 `source.used_once[(trigger, idx)] = b.turn` 去重。**`_manual_unit` 必须整段 `dict(e)` 保留 effects，只复制 trigger/steps 会丢该标记**。
  - 卡字段 **`pierce_armor`**（攻击时无视重甲）与 **`vs_air_atk`**（对抗空军 +N）：都在 `_combat_damage` 里生效，且**在 `not counter` 分支之外** → 主动攻击与反击都算（用户定义：对抗 = 不管攻防，只要打了就是对抗）。
  - `check_cond` 新增 `player_field: kredits|kredit_max|hand|deck`（剩余指挥点数一类条件）。
  - `attack_kill` 触发时 `extra={"killed": d}`，供复制/检索被消灭单位。
- 测试 `game/core/tests/test_manual_wuhei_silver.py` 重写为 **81/81**；全量 **389 项通过**；80 局 AI 回归 0 超时、平均 21.9 回合、48:32。
- **运维坑**：卡池持久化在 `data/cards_v2.json`，改完 `cardpool.py` 必须 `py -3.12 -m game.core.cardpool` 重建，否则服务端（`/api/cards`）仍返回旧卡池；随后再跑 `gen_cardlist_xlsx.py`（桌面 xlsx）与 `gen_cardlist.py`（md / cards.html / csv）。
- **用户偏好（重要）**：回复时**多做可视化「展示详情」**（卡片总览、机制对照图），直观有效。

## 2026-10-29（第七批）项目资产库（Project Drive）首次同步

- 资产库根 ID：**PQLgufWVFDeM**；已建「2039卡牌游戏」= **PGrANmtkVDKu**，其下「卡牌数据」= **PwCmOzgAyKAl**（「系统文件」= PRqdHLpEZTGI）。
- 本轮同步 3 个文件（均带 20261029 版本后缀，均对应 656 张卡池）：`2039_v2_完整卡牌列表_656张_20261029.xlsx`（85578B，6 Sheet 明细置顶）、`2039_v2_卡池数据_656张_20261029.json`（447948B）、`.csv`（109428B）。
- **上传流程（固定套路）**：`dir_create` → `file_upload`（返回 domain/path/headers/confirm_key/task_id）→ `curl -X PUT` 带全部 headers **且必须用 `-T 本地绝对路径`**（禁止 `--data-binary "路径"`，那样上传的是路径文本）→ `file_upload_complete`。curl exit 0 后必须 complete 才会落库。
- 用户本轮选定的同步范围 = **仅卡牌数据全套**；设计文档（md/html）、卡图素材、规则手册**尚未同步**，后续批次按需补。
- 归档约定：文件名带日期版本后缀，同一子目录内累积；改卡池后按同一目录结构追加新版。

## 2026-10-29（第七批补）恢复无黑早期 3 张银卡 → 无黑银卡 10/10 全手工

- 修正上一批的误操作：把 `MANUAL_SPECIAL_WUHEI` 从 7 张恢复为 **10 张**（早期 3 张「为了自由 / 第2军需连 / 第221工兵连」插回列表最前 + 本批 7 张）。无黑 special 槽位正好 10 个 → 10/10 全手工，自动生成的银卡被全部挤出。
- **规则（务必遵守）**：每个主国每个稀有度的槽位是固定的（无黑/白迁 special 各 10 个）。用户给新卡 = **追加**到该稀有度，不是替换；累计满槽位即自动挤出生成卡。白迁 special 目前 5/10 手工，还剩 5 个槽位待补。
- 测试 `test_manual_wuhei_silver.py` 同步补回 3 张旧卡的用例（`t_for_freedom` / `t_2nd_quartermaster` / `t_221_engineers`），分节编号 ①～⑩，共 **105/105**；全量 **413 项通过**；80 局 AI 回归 0 超时、平均 22.5 回合、37:43。
- 卡池 JSON / 桌面 xlsx / md / csv / cards.html 已重建，服务端 5210 已重启，返回无黑银卡 10 张全手工。

## 2026-10-31（第八批）白迁 5 张新银卡 + 衍生卡体系

- `MANUAL_SPECIAL_BAQIAN` 追加 5 张 → **白迁 special 10/10 全手工**（无黑、白迁两个主国银卡槽位均已填满，生成卡全被挤出）。
  新 5 张：E-1苏利（8k2 坦克 重甲1 7/6）、勒克莱尔v2-w（5k3 坦克 重甲1 6/5）、闪击战法（1k 指令）、苏尔轻型装甲指挥车（2k1 坦克 1/1）、云天之上（3k 指令）。
- **新机制**：
  - `rules.WEIGHT_CLASS` + `weight_class_of(cost)`：**轻型 ≤2 / 中型 3~5 / 重型 ≥6**（用户只说"轻型坦克"，分档是我定的）。
  - `effects` 新 op：**`develop`**（按 country + unit_types + weight_classes 从 `b.pool` 随机一张加入手牌，不动卡组、与抽牌无关）、**`add_card`**（按名把衍生卡加入手牌）、**`hq_grant`**（给总部挂持久脚本）。
  - `effects.DERIVATIVE_CARDS`：竞争战法（3k）、云天之王（4k）。**衍生卡不进卡池**（只在该常量里），因此抽不到、带不了，只能被 `add_card` 点名获得；标记 `derivative: True`。
  - `battle.Battle.hq_grants = {0:[], 1:[]}` + `effects.fire_hq_grants()`：`deploy()` 末尾在 `fire_all(ally_deploy)` 之后触发，source = 该方总部。
  - **「无法被敌方指令指向」**：`Unit.untargetable_by_orders`（卡字段同名）；`resolve_targets` 在 `ctx["is_order"]` 为真时排除它；`_resolve_order` 的 order_steps 分支传 `is_order: True`；**旧 key 分派分支拆成 `_resolve_order_key()` 并用 `_orderable(pid)` 过滤**（damage_unit / destroy_unit / damage_line / return_hand / suppress）。只免疫指令，单位攻击照常。
  - `add_keyword` 给闪击时：若目标 `just_deployed`，立刻 `refresh_turn()` 并恢复 `just_deployed=True` → 「部署时获得闪击」当回合即可行动（否则会错过 deploy 里的闪击判定时机）。
  - `resolve_targets` 的 `of` 支持 `"deployed"`。
- 测试 `test_manual_baqian_silver.py` **96/96**（原 46 + 新 50）；全量 **463 项通过**；80 局 AI 回归 0 超时、平均 21.4 回合、41:39。
- 用户原话中「中型或中型坦克 / 中型或中型战斗机」是笔误 → 按 **中型或重型** 实现。
- 卡池 JSON / 桌面 xlsx / md / csv / cards.html 已重建；衍生卡泄漏检查通过（卡池里搜不到竞争战法 / 云天之王）。服务端 5210 已重启。

## 2026-11-01（第九批）大累 5 张金卡 + 免疫 / 临时增益 / 检索抽牌

- 新增 `MANUAL_ELITE_DALEI`（大累共和国，code `dalei`，主国，参照日本玩法）5 张精英卡，注册进 `MANUAL_SPECS` → **大累精英 5/5 全手工**。目前手工卡分布：无黑 elite5 + special10、白迁 elite5 + special10、大累 elite5；拿加 / 伊希维亚 / 末国三个主国仍是生成卡。
  卡表：ktl-c2（2k2 战斗机 2/2，支援阵线不可被攻击）、雷霆破晓（2k 指令，全体 2 伤 + 自失 1 槽）、闪电征服（2k 指令，友方全体免疫 + 闪击至回合结束）、D287（3k1 战斗机 1/3，部署抽 2 张 1 费单位）、F-35-D-2040（4k2 战斗机 伏击 3/4，未受伤 +2 攻与奋战）。
- **新机制**：
  - `rules.KW_IMMUNE`（免疫）：**不受任何伤害 + 不被敌方指令与敌方效果指向**。实现在 `_apply_damage`（伤害归零）与 `resolve_targets`（按 owner 排除）。只由效果临时授予，没有卡自带。
  - `add_keyword` 支持 **`until: "end_of_turn"`** → `Unit.temp_keywords` 记录 `(kw, turn)`；`begin_turn()` 开头清理 `expire < turn` 的条目（turn 已 +1，即上回合获得的全失效）。
  - `Unit.untargetable_in_support`（卡字段同名）：`legal_targets` 中 `t.line == HOME_LINE[t.owner]` 时跳过；只挡被攻击，不挡自身出击。
  - `Unit.if_undamaged = {"atk":2,"keywords":[KW_FURY]}`：`undamaged` = `hp >= max_hp`；`has()` 与 `eff_atk` 都吃它，掉血即回落。
  - `draw` op 支持 **`filter`**（如 `{"field":"cost","op":"==","value":1}`）→ `Player.draw(where=...)` **检索式抽牌**：从卡组里找出符合条件的牌入手牌，找不到就停（不疲劳）。配套 `_card_match` / `describe_card_filter`。
- 测试 `game/core/tests/test_manual_dalei.py` **67/67**；全量 **530 项通过**；80 局 AI 回归 0 超时、平均 21.1 回合、35:45。
- 测试脚手架踩坑：① `deploy()` 会把手牌那张牌 pop 掉，抽牌类断言的基线要写在部署**前**（`hand[before-1:]`）；② 敌方单位要行动必须先 `b.current = pid`，否则 `legal_targets` / `attack` 直接返回空；③ `move` 会因「敌方控制着前线」失败，测试要让前线空着。

## 2026-11-01（第十批）伊希维亚 5 张金卡 + 召唤 / 手牌花费光环 / 双触发

- 新增 `MANUAL_ELITE_YIXIWEI`（伊希维亚及爱尔兰联邦，code `yixiwei`，英国玩法线：防守反击/烟幕守护/海空一体）5 张精英卡 → **伊希维亚精英 5/5 全手工**。目前手工卡：白迁 elite5+special10、无黑 elite5+special10、大累 elite5、伊希维亚 elite5；拿加 / 末国两个主国仍是生成卡。
  卡表：HMS 伊希海峡号（4k 指令）、AUTRA（3k **反制**）、第一空降旅（3k1 步兵 3/5）、台风4000-AH（4k2 战斗机 闪击 4/4）、前线慰问（4k 指令）。
- **新机制**：
  - op **`summon`**（召唤）：按 country / unit_types / weight_classes 从 `b.pool` 取 N 张单位卡**直接放进阵线**，不经手牌、不耗指挥点、不算部署；可 `keywords` 授予（闪击会立刻 `refresh_turn()`）。配套 `Battle.summon(pid, card, line)`。区别于 `develop`（开发＝进手牌）。
  - **手牌花费光环** `card["hand_cost_aura"] = {"cost": 2, "exclude_own_country": True}`：`Battle.hand_cost_bonus(pid, card)` / `Battle.eff_cost(pid, card)`；`can_deploy` / `deploy`（含支援线满退款）/ `state` 的 `eff_cost`+`cost_mod` 全部走它。前端 `app.js` 手牌显示 `eff_cost`，被抬高时角标 `.cost-up` 变红加感叹号，置灰判定也改用 `eff_cost`。
  - 新触发器 **`attacked`**（`_combat` 开头，防守方非总部时触发）与 **`targeted_by_order`**（`resolve_targets` 在 `is_order` 时把真正被选中的敌方 uid 记进 `ctx["order_targeted"]`，`_resolve_order` 结束后统一触发；旧 key 分派分支用 `Battle._note_order_target(caster, t)` 逐个触发）。
  - `check_cond` 新增 **`unit_count`**：`{"unit_count": True, "line": "front", "owner": "any", "op": "==", "value": 0}`（「若前线没有单位」）；`describe_cond` 同步。
  - `cardpool._manual_counter()`（新增）：手工**反制卡**构造函数，`cm_trigger` 直接指定事件（本次用 `enemy_order`，引擎原本就实现为「抵消该指令并抽 1 张牌」）。
- 测试 `game/core/tests/test_manual_yixiwei.py` **70/70**；全量 **600 项通过**；80 局 AI 回归 0 超时、平均 21.6 回合、44:36。
- **测试脚手架坑**：这个引擎里**前线单位只打相邻阵线**（`legal_targets` 取 `lines != u.line`），所以两个单位同在前线时**互相打不到**；要测「被攻击」应把目标放在己方支援阵线、敌方单位放前线。

## 2026-11-28 副国整体移除

- 用户要求「移除所有副国」：**10 个副国（是哈马/印度/加大/墨东哥/巴西/北末/南非/矿华/戴荷兰/卡塔赫纳）、150 张副国卡全部下线**；卡池 656 → **506 张**（6 主国×50 + 8 盟国×25 + 6 总部）。
- 核心改动：`rules.py` 删 `MINOR_PER_WEIGHT`/`DECK_MINOR_MAX`（`TIER_MINOR` 仅留作旧存档识别）；`countries.py` 删 `MINOR_NATIONS`，`quota/nation_card_count` 对历史 minor 返回空/0；`cardclass.py` 删副国数值 +2；`cardpool.py` 按 `ALL_NATIONS` 重生成卡池；`deck.py` 副国配额改拒绝、自动构筑忽略 `minors` 参数（保留兼容旧调用）。
- API/前端：`bootstrap` 不再下发 `minor_max` 与副国国家；`/api/sim` 不再抽副国；`app.js` 删 edMinors 网格、副国统计/校验/徽标与加载校验；`index.html` 删副国选择区和筛选选项。静态 `cards.html`/`cardclass.html`、卡表 MD/CSV、预设卡组、测试与存档（含 profile 收藏里的 150 张副国卡、`decks_v2.json` 的旧 fenlan 残留）全部刷新。
- 验证：全量核心测试 24/24 文件通过；API pool=506、nations=14（仅 main/ally）、`tier=minor` 返回 0、sim 6 局 0 超时；6 国实战 5 胜 1 负 0 超时。

## 2026-11-30 资产库 / 记忆 / 金卡分析同步

- **金卡强度分析复核**：`2039_金卡强度分析_20261126.md` 补 11-30 复核说明与修改记录；与 `data/cards_v2.json` 全量比对 30 张金卡数值/词条/效果一致，副国移除只影响限定/普通档（154/222），金卡 30/30 不变，四梯队与 TOP5 排名维持。
- **资产库追加 6 个新版本文件**（新日期后缀，不覆盖 20261029/20261116 历史）：`卡牌数据/` 下 506 张 json/csv/xlsx；`2039卡牌游戏/` 下金卡强度分析、项目计划、项目动态。桌面 xlsx 重生成为 506 张（原为 656 张旧版）。
- **WorkBuddy 内置项目计划**：todo 列表原先为空，新建 7 条（5 待办：伊希维亚银卡 10 张 / 撤退口径待定 / 山地扩展 / 限定普通档手工化 / 平衡性迭代；2 条已完成里程碑：副国移除、本次资产同步）。
- 运维提醒：资产上传遇过一次限流（406450），隔几秒重试即可；上传必须 `file_upload` 拿 URL → curl -T PUT → `file_upload_complete` 落库三步齐全。

## 2026-12-07 大累金卡替换：ktl-c2 → 豹2A5

- 按用户给定卡面替换 `MANUAL_ELITE_DALEI[0]`：**豹2A5 9k3 坦克 重甲2 9/8；攻击时获得 -1 重甲；部署：抑制所有具有守护的单位**（用户报数按费用/行动费/攻/防顺序）。ktl-c2 从卡池彻底移除。
- 引擎新增两项能力（`effects.py`）：① selector 的 `keyword` 键——按关键词筛目标，用 `u.has()` 含光环授予（如守护）；② op `armor_mod`——增减重甲，钳制 0~3，降到 0 时移除重甲关键词与 params。`describe_target`/`describe_step` 同步文案。
- **踩坑**：`describe_target` 内曾有一处局部 `from . import rules as R`（unit_type 分支），导致同函数后面的 keyword 分支引用 R 报 `UnboundLocalError`；删掉局部导入、统一用模块顶部全局 R 即可。
- 抑制守护按全场口径（敌我通吃），与「战略重心」一致。测试：`test_manual_dalei.py` 换 73/73；全量 24/24 文件通过；AI 回归首跑 1 局偶发超时、两次复跑 0 超时。
- 卡池重建 506 张，卡表 MD/HTML/CSV/xlsx 全刷新，金卡分析重估豹2A5 为 T2（TOP5 不变），5210 已重启并验证 API 仅返回新卡。

## 2026-12-07（补）莫斯克198师伤害口径修正

- 用户口径：「对战伤害」只指打单位或被单位打；「造成的伤害」目标含总部，「单位」仅指单位。故莫斯克198师光环由「造成的对战伤害 +3」改为「造成的伤害 +3」。
- 实现：`battle.attack` 攻击总部分支在 `dealt = eff_atk` 后加入 `aura_dmg_bonus(u)`（与打单位路径的 `_combat_damage` 一致，两条路径独立、不会重复）；`effects.describe_aura` 两处文案及 `cardpool` note 改为「造成的伤害 +3」。
- 测试：`test_manual_elite` 新增 `t_aura_damage_on_hq`（5 攻对总部 8 伤），专项 47/47、全量 24/24 文件通过。
- 踩坑：测试里把单位从前线移到支援线不能直接 `b._place`（不清原槽位→光环被算两次变 +6）；也不能用 `b._remove`（会把 `alive` 置 False→被反制分支拦住）。正解是手动 `b.lines[old_line][old_slot] = None` 再 `_place`。

## 2026-12-12 伊希维亚 10 张手工银卡 → 六国银卡收官

- 按用户给定数值/文案逐张写入 `MANUAL_SPECIAL_YIXIWEI` 并注册 `MANUAL_SPECS`，占满 special 槽位：皇家空军地勤、CL台风90、最光辉的时刻、第二次机会、黑鹰-42、SPC·飞鸟、卡兰巴托、舍伍德高地人团、RFA台风、电子实验战斗机。**手工卡累计 90 张（金30 + 银60），六国银卡 60/60 全手工**。
- **五代机体系**（用户授权自定）：`cardpool._tag_gen5()` 给所有伊希维亚战斗机 + 多伦飞鱼KL3 打 `gen5` 标签（共 10 张），作为伊希维亚卡牌体系。多伦飞鱼KL3（1k1 1/3 普卡）由用户指定替换 w3 的「战略撤退」普通槽位，**不是衍生卡**。
- 引擎新增：`hand_cost_aura` 支持 `only_tags`/`only_country`（负面花费 -3 生效）；`buff_hand`（改手牌卡数值）、`hand_op_cost`（改撤退回手卡行动费）、`op_cost_zero_this_turn`（回合级归零，battle.temp_op_zero 记录、回合结束还原）、`count_then`（单位 flags 计数，三次自毁）、`copy_chosen_to_deck` + `_HandProxy`（手牌/单位联合候选，走 uid 指向）、`set_atk_to_hp`；抽牌回指 `last_drawn`、develop 的 `tags` 筛选；`direct_target_steps` 加 NO_PICK_OPS / CONTEXT_OFS 白名单，避免指定卡名召集与语境回指被误判为指向。
- 踩坑：① `_manual_unit` 要求单位卡必须有 `effects` 字段（皇家空军地勤一开始漏写）；② 手牌花费光环文案需处理负数与标签映射；③ 指定卡名的 summon 不能走 choose 指向，否则「没有符合条件的目标」。
- 验证：专项 `test_manual_yixiwei_silver.py` 57/57、全量 25/25 文件通过、AI 回归 80 局 0 超时；卡池 506 张导出全刷新（结构 unit299/order154/cm47/hq6），5210 重启并 API 确认 10 张银卡与 10 张 gen5。
