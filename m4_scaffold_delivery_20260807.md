# M4 前端脚手架交付

**时间**：2026-08-07
**状态**：✅ 交付，全量回归 107 passed

---

## 交付内容

### 技术栈
| 层 | 选型 | 版本 |
|---|---|---|
| 框架 | Vue 3 (Composition API) | 3.x |
| 构建 | Vite | 8.2.1 |
| 状态 | Pinia | 2.x |
| 路由 | Vue Router (hash mode) | 4.x |
| 样式 | Tailwind CSS | 4.x |
| HTTP | Axios | 1.x |

### 工程结构
```
client/
├── index.html
├── vite.config.js
├── package.json
├── src/
│   ├── main.js              # 入口：Pinia + Router + CSS
│   ├── main.css             # Tailwind + 暗色主题变量
│   ├── App.vue              # 1280×720 固定视口
│   ├── api/index.js         # Axios 实例 + Bearer token + 8 组 API
│   ├── router/index.js      # 9 条路由 (hash mode)
│   ├── stores/
│   │   ├── auth.js          # 登录/登出/同步
│   │   └── game.js          # 卡牌/牌组/匹配/对战
│   ├── composables/
│   │   ├── useBattleEngine.js  # 纯前端 5 车道 8 回合引擎
│   │   └── format.js           # 余额/段位格式化
│   ├── views/
│   │   ├── LoginView.vue       # 登录页
│   │   ├── LobbyView.vue       # 大厅 + 排行榜预览
│   │   ├── ShopView.vue        # 卡包商城 (L1-L8)
│   │   ├── CollectionView.vue  # 卡牌库 (筛选/排序)
│   │   ├── DeckEditorView.vue  # 牌组编辑 (20张)
│   │   ├── MatchQueueView.vue  # 匹配队列
│   │   ├── BattleView.vue      # 5车道对战
│   │   ├── ResultView.vue      # 结算页
│   │   └── LeaderboardView.vue # 段位排行榜
│   └── assets/placeholder/  # 96 张白迁占位图
```

### 关键决策

1. **hash mode** — `createWebHashHistory()` 避免 Flask SPA fallback 与 API 路由冲突
2. **纯前端对战引擎** — M4 要求：`useBattleEngine.js` 离线模拟 8 回合制，不上 WebSocket
3. **Flask 托管** — `app.py` 新增 `serve_spa()` catch-all 路由，`dist/` 直接由 Flask 提供
4. **Mock fallback** — 所有 API `catch {}` 块含 `// TODO: backend` 注释，未阻塞页面交互
5. **1280×720 固定视口** — Tailwind 用 `w-[1280px] h-[720px]` 锁定，不做移动端

### 构建结果
- Vite build: **200 modules** → dist/ `index.html` + 48 chunk 文件
- 总产物 ~479 KB (gzip ~280 KB)
- 编译时间 647ms

### 回归测试
- `m1_demo/tests/` + `game/tests/` → **107 passed, 0 failed**, 2.71s

### 服务端变更
- `app.py`：新增 `CLIENT_DIR` + `serve_spa()` catch-all（`/` 和 `/<path>`）
- `index()` 旧 Jinja2 → 改发 `dist/index.html`
- API 路由 (`/api/*`) 不受影响

---

## 已知缺口 (M4 后续)

| 项 | 优先级 | 备注 |
|---|---|---|
| 登录接真实主站 JWT | P0 | 当前 `authStore.login` 调 `/api/login`，但 M4 后端未就绪时 mock 静默跳过 |
| 卡牌真实数据绑定 | P0 | 所有视图用 `card.atk || card.level * 12` 兜底 |
| WebSocket 替换纯前端引擎 | P1 | M5+ 任务 |
| Playwright e2e 录屏 | P1 | xbrowser 不可用，等环境恢复 |
| 机器人 is_bot 字段 | P2 | MatchQueueView 未展示机器人标识 |
| 编制卡 UI | P2 | M4-D |
| 真卡图替换占位图 | P3 | M4-E |
