# 2039 卡牌游戏

类 KARDS 的二战题材卡牌对战游戏。Python 规则引擎 + Flask 服务端 + 原生前端。

## 技术栈

- **后端**：Python 3.12 + Flask（`v2_server.py`，端口 5210）
- **规则引擎**：`game/core/`（战斗、效果、词条、卡池、构筑、成长、新手任务）
- **前端**：原生 JS/CSS/HTML（`v2_web/`），作战指挥界面 + 构筑器 + 规则图鉴

## 目录结构

```
game/core/        规则引擎
  battle.py       战斗流程、阵线、单位与回合
  effects.py      效果脚本引擎（触发器 + 步骤 op）
  rules.py        词条、稀有度、构筑规则
  cardpool.py     卡池生成与手工卡注入
  deck.py         卡组合法性与自动构筑
  progression.py  账号成长与开包
  newbie.py       新手任务状态机
data/             卡池数据（cards_v2.json / csv）与预设卡组
v2_web/           前端单页应用与静态卡表
scripts/          卡表导出、预设卡组、实战回归脚本
game/core/tests/  核心测试（25 个文件）
```

## 运行

### 方式一：静态版（无需后台进程）

Python 引擎通过 Pyodide 跑在浏览器里，卡池与存档都在本地，不需要启动服务端。

- **在线**：https://fyvhi6-zypfeh-nydcoh.github.io/2039-card-game/ （GitHub Pages，零后台）
- **本地**：用任意静态服务器打开 `v2_web/index_static.html`，例如
  ```bash
  cd v2_web && py -3.12 -m http.server 8099
  # 浏览器打开 http://127.0.0.1:8099/index_static.html
  ```
  注意：`file://` 直接双击不可用——浏览器禁止本地页面 fetch WebAssembly 运行时。
- 静态资源改动后重新打包引擎：
  ```bash
  py -3.12 scripts/build_static.py     # 生成 v2_web/engine_bundle.js
  ```
- 存档保存在浏览器 `localStorage`（键名 `2039_state`），清缓存即重置。

### 方式二：Flask 服务端（可多账号）

```bash
py -3.12 v2_server.py
# 浏览器打开 http://127.0.0.1:5210
```

重建卡池与导出：

```bash
py -3.12 -m game.core.cardpool      # 生成 data/cards_v2.json
py -3.12 scripts/gen_cardlist.py    # 刷新 Markdown 卡表与静态页
py -3.12 scripts/gen_cardlist_xlsx.py  # 刷新桌面 xlsx
```

## 当前进度

| 项目 | 状态 |
|---|---|
| 卡池 | 506 张（6 主国 × 50 + 8 盟国 × 25 + 6 总部） |
| 金卡（精英） | 30/30 全手工 |
| 银卡（特殊） | 60/60 全手工（六国收官） |
| 手工卡合计 | 90 张 |
| 词条 | 10 个真词条 + 效果触发词体系 |
| 测试 | 25 个核心测试文件、AI 回归 80 局 0 超时 |

## 测试

```bash
for f in game/core/tests/test_*.py; do py -3.12 "$f"; done
py -3.12 game/core/tests/test_ai_regression.py
```

## 设计说明

- 「无随机字样 = 指向」：卡面未写「随机」的效果由玩家点选目标。
- 「抑制」按 KARDS 官方口径：失去所有关键词与能力，数值回卡面，已损失血量不回复。
- 部分机制为项目简化实现（如撤退统一回手），已在卡面文案与 `rules.py` 中注明。
