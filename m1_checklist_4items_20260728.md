# M1 第四章 checklist 4 项补齐（2026-07-28）

验收前提：greedy 50.6% / avg_turns 4.96 / 车道均衡 / 0 警告 / pytest 52 已通过。
本轮补齐 4 项 checklist 并交付新 pytest_report.html（**72 passed**）。

## ① 投降防刷实测（3 次 / 6 次触发）— test_surrender_abuse.py（5 用例）
逻辑对齐 `app._resolve_battle_end`：连降计数仅在投降时 +1，正常战斗清零；`apply_surrender(基础, 连降)`。
- 第 3 次连续投降 → 倍率 0.5（基础 8万 → 4万）✓
- 第 6 次连续投降 → 倍率 0.0（**无奖励，防刷封顶生效**）✓
- 第 7~9 次仍 0 ✓
- 正常打完一局 → 计数清零，下一局投降按第 1 次计 ✓
- 阶梯实付：72k → 56k → 40k → 40k → 40k → 0 ✓
（倍率阶梯 0.9/0.7/0.5/0.5/0.5/0.0 与 surrender.py 一致）

## ② 段位跨级降级 — test_rank_demotion.py（6 用例）
M1 两档：新兵[0,999] ±10 / 尉官[1000,1999] ±22；尉官 <1000 → 降级新兵。
- 尉官 1000 输 -11 = 989 → 降级新兵 ✓
- 尉官连续 3 败逐级掉落（每次用对应段位扣点）：1015→1004(尉)→993(降新兵)→983(新兵-10) ✓
- 尉官 1005 输 → 994 直接降新兵 ✓
- 尉官 1011 输 =1000 仍不降级（边界内）✓
- 新兵分数下限 0 ✓
- 升 1000→尉，再输→989 降级（跨级往返）✓

## ③ 每日任务日上限 60 万 — test_daily_cap.py（5 用例）
**代码变更**：`tasks.py` 原 4 任务 + `DAILY_REWARD_CAP=500_000`，与文档/用户口径不符。
对齐 module_02_api.md §7：扩为 **7 任务**（名义 190 万/天），`DAILY_REWARD_CAP=600_000`。
`claim_reward` 改为实付 = min(任务奖励, 当日剩余额度)，额度用尽领取为 0；新增 `claimed_total` 累计。
- CAP 常量 = 600,000 ✓
- 名义总额 190 万 > 60 万（上限才有意义）✓
- 7 任务定义 ✓
- 完成并领取全部 7 任务 → 实付恰好 60 万封顶（<190 万）✓
- 额度用尽后再领 30 万任务 → 实付 15 万（截到剩余），`claimed_total` 恒 =60万 ✓
- `get_total_claimable` 不超过剩余额度 ✓

## ④ 主站扣款幂等压测 100 次 — test_idempotency.py（3 用例）
`mock_main_station.deduct` 以 `order_id` 做幂等键。
- **同一 order_id 提交 100 次 → 仅扣款 1 次**，后 99 次 `cached=True`，余额稳定（1000亿-50万）✓
- 100 个不同 order_id → 各扣一次（共 -100×50万）✓
- 参数缺失/金额 0 → 400 不扣款 ✓
环境注：捆绑 Python 无 Flask，新增 `tests/_flask_stub.py` 注入 flask 替身（保留真实 route 逻辑 + SQLite 持久化），生产仍用真实 Flask。

## 变更文件
- `m1_demo/tasks.py`：7 任务 + 60 万日上限 + 实付截断（cap 对齐文档）
- `m1_demo/tests/test_tasks.py`：对齐新 task_id（daily_battle_3→daily_play_3、daily_country_5→daily_use_5_countries）、7 任务断言
- `m1_demo/tests/test_surrender_abuse.py`（新增）
- `m1_demo/tests/test_rank_demotion.py`（新增）
- `m1_demo/tests/test_daily_cap.py`（新增）
- `m1_demo/tests/test_idempotency.py`（新增）+ `m1_demo/tests/_flask_stub.py`（新增）
- 清理调试中间文件

## 测试总数
pytest 72 passed（原 52 + 新增 20）：battle 10 / surrender 7 / rank 7 / rank_demotion 6 / daily_cap 5 / tasks 7 / idempotency 3 / balance 8 / card_generator 7。
交付物：`m1_demo/pytest_report.html`（77.5 KB，自包含）。
