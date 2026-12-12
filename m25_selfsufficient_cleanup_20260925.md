# M2.5 自给自足改造 + 产品大扫除（2026-09-25）

> 执行者：项目控制会话
> 范围：Python全栈工程师工作区
> 前置决策：主站 `2039_First_International` 属**另一个项目**，本项目不再依赖它

---

## 一、M2.5 改为「游戏端自给自足」

### 改动前的问题
1. `sync_profile.py` 硬依赖主站 `main.db` 的 `users`/`countries` 表（`MAIN_DB_WIN` 绝对路径）。
2. `tech_addons` 恒为 `[]`（注释「等主站上线」），附加科技链路从未启用。
3. demo 的 `/login` 发的是 `local_xxxx` 假 token，**不是 JWT** → `verify_token` 必失败 → 每次 `/sync` 都静默回落到 mock。
4. `do_sync` 返回嵌套 `country.id`，而 demo 读顶层 `country_id` → 恒取默认值。
5. `game.db` 停留在 M3 版（7-29），缺 M4-A 的 7 张 `game_pack_*` 表；`game.db.init_db()` 全项目启动时无人调用。
6. `seed.py` 通过 `../../m2_demo/card_pool.json` 跨目录读数据源。

### 改动内容

| 文件 | 变更 |
|---|---|
| `game/db/data/card_pool.json` | **新增**（从 `m2_demo/card_pool.json` 迁入，499KB / 1224 卡）|
| `game/db/seed.py` | 数据源路径改为 `game/db/data/card_pool.json`，去掉跨目录依赖 |
| `game/db/__init__.py` | 新增 `game_local_user` 表（游戏端本地玩家注册表）|
| `game/sync/sync_profile.py` | 重写为**本地优先**；新增 `issue_token` / `register_local_user` / `fetch_local_user` / `fetch_user_profile` / `_load_local_addons`；`SYNC_VERSION` 3 → **4**；`main_station_available()` 存在性守卫 |
| `game/tests/test_sync.py` | 重写（20 → 33 例）；修复 fixture 真实缺陷：原 `monkeypatch` 打的是 `game.db.get_game_db`，而 `sync_profile` 是 `from ..db import get_game_db` 早绑定，**实际写的是真库** |
| `m1_demo/app.py` | 登录改发**自签 JWT** + 注册本地档案；启动时调用 `game.db.init_db()`；SPA 路由在 `dist` 缺失时返回 503 提示页而非 500 |

### 自给自足后的数据来源优先级
```
玩家档案：
  1. 主站 main.db（仅当文件存在；查无此人/异常 → 静默降级）
  2. game_user_sync（同步缓存）
  3. game_local_user（本地注册表）
科技数据（恒为游戏端自有）：
  national_tech ← game/db/data/card_pool.json
  tech_addons   ← game.db 的 game_tech_addon 表（默认空，非「待主站」）
```
边界规则：主站明确返回「无国籍」→ 拒绝，不降级；主站查无此人 → 降级本地。

### 验收（实测）
- 全量回归：**145 passed / 0 failed / 0 errors**（改造前为 115 passed / 2 failed / 18 errors）
- 端到端冒烟（Flask test client）：`/login` → 302；`/api/game/sync` → **200**，`source=game_local`，`country=13 白迁共制共和国`，`tier=1`，`national_tech` 12 类，`unlocked_card_levels` 8 兵种类全 8 级
- `/api/pack/tiers` → **200，6 档**（game.db 表就绪后 M4-A 接口首次可用）

---

## 二、卡图全量删除（移入系统回收站）

- `client/public/assets/cards/` —— **2016 张 / 29M**，已移入回收站，可从回收站还原
- `client/dist/assets/cards/` —— 1764 张（随整个 `client/dist` 一并回收）
- **保留**美术生成脚本：`scripts/gen_card_art.py`（L1-L7 程序化）、`scripts/fill_l8_pil.py`、`scripts/process_doubao_l8.py`
- **注意**：L8 曾有 18 张豆包 AI 真图，**无法用脚本重建**，如需保留请从回收站还原
- 移除 `game/tests/test_card_art.py`（其测试目标已删除）

---

## 三、废物大扫除（全部移入回收站）

| 类别 | 内容 | 规模 |
|---|---|---|
| A 纯垃圾 | `m1_demo/_*.py` 11 个调试脚本、30 个 `*.log`、`htmlcov/`、`.coverage`、3 处 `.pytest_cache`、`.pytest_tmp`、全部 `__pycache__`、根目录 `_countries.txt`/`_find_tasks.py`/`_tasks_out.txt`/`check_v4.py`/`list_protos.py`/`syntax_check.py`/`extract_docx.ps1`/`read_docx.ps1` | 小 |
| B 中间产物 | `build_2039_game.js`、`build_2039_game_v2.js`、`batch03.docx`、`m2_demo/`（694K，数据源已迁出）、`client/dist/` | ~24M |
| C 依赖 | `client/node_modules/` | 73M |

**保留**：`scripts/` 全部美术脚本、根目录 `gen_doubao_l8.py`/`gen_veteran_csv.py`/`doubao_batch_gen.py`（美术重做时要用）、`m1_demo/` 的非下划线源码与交付物（`e2e_demo.py`/`demo_driver.py`/`stats.json`/`pytest_report.html`）、全部 `*.md` 文档。

---

## 四、前端重建方式（因 dist 与 node_modules 已清）

```bash
cd client
npm install
npm run build      # 产物 → client/dist，Flask 自动托管
```
未构建时访问 `/` 会看到 503 提示页，后端 API（如 `/api/pack/tiers`）不受影响。

---

## 五、仍未处理（明确不在本次范围）

1. **前后端契约不一致**：`client/src/api/index.js` 发 `{tier}`，后端读 `tier_id`。
2. **ShopView.vue 仍是 mock 版**：硬编码 8 档，未接 `/api/pack/tiers` 的 6 档配置。
3. **`start_2039.ps1` 路径失效**：仍指向 `~\.qclaw\workspace-tfxjjhfnjialcuju\game`。
4. 主站扣款接口、M4-B 编制卡、M4-D 机器人、M5 WebSocket 真联机。
