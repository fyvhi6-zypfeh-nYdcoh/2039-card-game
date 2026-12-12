# 2039 第三批开发文档：module_02 & module_04 完整重写

## 时间
2026-07-23 21:40–21:50

## 目标
根据第三批开发提示词（第六步 ~ 第八步），将已有的 `module_02_api.md` 和 `module_04_battle_logic.md` 完全重写对齐新规格。

## 关键变更

### module_02_api.md (v3.0)
- **完全重写**，从 Flask+Socket.IO 改为内网 WebSocket 架构
- 误差码：字符串→数值（0=成功, 4001~4005, 5001~5003）
- 经济单位：统一为"无黑元"，卡包价格 50万~2亿，硬上限 1000亿
- 新增每日任务完整列表（7个任务，总计 190万/天）
- 新增卡包购买流程（含 order_id 幂等、主站扣款顺序）
- 新增 matching API（enter/cancel/status，2s 轮询）
- 完整 WebSocket 消息字典（8 种客户端→服务端 + 12 种服务端→客户端）
- 完整主站 API 对接清单（5 必开 + 2 可选）
- 新增对战端状态机（IDLE→MATCHING→IN_BATTLE→DISCONNECT→IDLE）

### module_04_battle_logic.md (v3.0)
- **完全重写**，从 ATK+DEF 战力模型改为纯 ATK 比较
- 国力机制：初始 6 → +1/回合 → 上限 12（非回合数=费用）
- 出牌规则：20 张固定牌组 + 0–3 编制卡，初始手牌 5 张
- 车道结算：5 线依次结算，纯 ATK 比较，同卡道路径清除
- 胜负：3 胜即赢 / 核打击卡直胜 / 5 回合后 HP 总决
- 科技修正系数：匹配时确定，全场不变（默认 1.0）
- 堆叠加成：第 2 张 +5%，第 3 张 +10%，第 4 张 +15%
- 投降惩罚：surrender_count（0–5 正常 / 3–5 减半 / ≥6 清零，每日重置）
- 断线处理：60 秒等待，连续 3 次禁 30 分钟
- 战斗奖励：胜 +5 万（10 胜封顶），3 连胜 +15 万，5 连胜 +30 万
- 防作弊体系：服务端验证 + 哈希链 + 幂等扣款 + 操作序列日志
- 完整对战状态机 + 伪代码（BattleEngine 主循环）

## 文件列表
- C:\Users\xiaob\.qclaw\workspace-tfxjjhfnjialcuju\module_02_api.md (14 KB)
- C:\Users\xiaob\.qclaw\workspace-tfxjjhfnjialcuju\module_04_battle_logic.md (15 KB)

## 下一步（待确认）
- module_05_frontend.md（前端页面结构）
- module_06_deployment.md（部署方案）
- module_07_milestone.md（开发里程碑）
- 主站 MCP 工具配置（auth/verify, economy/deduct 等内网 API 实现）
