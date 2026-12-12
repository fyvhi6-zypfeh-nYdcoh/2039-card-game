# M2.5 ATK 倍率接入 & 蓝图集成完成 (2026-07-29 16:44)

## 本轮完成

### 1. 蓝图注册
- `game/sync/routes.py` → Flask `/api/game/sync` + `/api/game/sync/status`
- `app.py` 已 `register_blueprint(sync_bp)`，无需额外端口

### 2. `/sync` 路由升级
- demo 模式下 `do_sync()` → 从主站 `main.db` 读真实 country_id/tier/ATK 倍率
- 主站不可用时 fallback mock（`_safe_mock_get`）
- `country_id` 写入 session，供战斗时提取

### 3. ATK 倍率到战斗引擎
- `atk_booster.py` — 12 类兵种→8 列倍率表，`apply_lanes()` 注入 `_effective_atk`
- `battle_engine.py` — `getattr(pc, '_effective_atk', pc.atk)` 零侵入兼容
- 现有 M1 引擎完全不受影响（无 `_effective_atk` 时退回 `pc.atk`）

### 4. 修复清单
| 问题 | 方案 |
|---|---|
| `bomber→air` 覆写 `fighter→air` | `max(result.get(cat, 0), best)` |
| 相对导入链断裂 | 新建 `game/__init__.py`，统一 `..db` |
| Python 内置异常名冲突 | 自定 `_TokenError`/`_UserNotFound`/`_NoCountry` |
| 空车道随机判负 | 双方 0 HP → 跳过不计数 |
| COUNTRIES 断言 (24→22) | 对齐 card_pool.json |
| 测试异常断言过时 | `PermissionError`→`_TokenError` / `_NoCountry` |

### 5. 回归
92 passed, 0 failed (m1_demo/tests/ + game/tests/)

## 下一步
- 端到端验证：启动 Flask(5001) + Mock主站(5000) → 登录→sync→抽卡→编队→战斗
- `apply_lanes()` 接入 `start_battle()` 流程
- M2 sim_battle 对接真实 country tier + ATK 倍率
