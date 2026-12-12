# M4-E 真卡图交付报告

日期：2026-09-05
状态：L1-L7 PIL 程序化卡图完成，L8 豆包金卡待外部生成

## 一、交付内容

### 1. L1-L7 PIL 程序化卡图（已完成）
- **数量**：21 国 × 12 兵种 × 7 级 = **1764 张**
- **位置**：`client/public/assets/cards/{21 dirs}/l{level}_{category}_001.png`
- **规格**：320×480 PNG，单张 5.6KB~9.7KB（远低于 400KB 上限）
- **命名**：`l{level}_{category}_001.png`，idx 恒 001（每国每兵种每级仅 1 张）
- **配色**：L1 灰 `#6b6b6b` → L7 红（带光效），L4+ 增加发光效果

### 2. L8 豆包金卡（待外部 AI 生成）
- **数量**：21 国 × 12 兵种 = **252 张**
- **提示词 CSV**：`C:\Users\xiaob\Desktop\M4_E_豆包L8提示词.csv`（252 条，21 国口径）
- **后处理脚本**：`scripts/process_doubao_l8.py`（裁切 320×480 + 金边 `#d9a341`）

### 3. 生成脚本
- `scripts/gen_card_art.py` — L1-L7 PIL 生成（中文用 msyh.ttc，emoji 用 seguiemj.ttf）
- `scripts/process_doubao_l8.py` — 豆包 L8 后处理

## 二、关键修复

### 中文乱码修复
初始生成时，中文文字（兵种名/国家名）全部渲染为方块（□□□）。根因：字体优先用了 `seguiemj.ttf`（emoji 字体，不含中文字形）。

**修复**：字体分离
- emoji 图标 → `seguiemj.ttf`（彩色 emoji）
- 中文文字 → `msyh.ttc`（微软雅黑，Windows 自带，验证可渲染「步兵」「白迁共制共和国」）

### 验证结论
- L1 卡图：L1 标记 + 白迁共制共和国 + 步兵 + 头盔图标，中文清晰无乱码
- L7 卡图：红色边框 + 红光 + 导弹图标，等级配色正确

## 三、前端集成

- `useBattleEngine.js` 新增 `cardURL(card)`：按 `country_id → 目录名` + level + category 生成 `/assets/cards/{dir}/l{level}_{category}_001.png`
- `CollectionView.vue`：卡图 `:src="cardURL(c)"` + `@error` fallback 到占位图
- Vite build 成功，1764 张卡图已复制进 `client/dist/assets/cards/`

## 四、测试

- 新增 `game/tests/test_card_art.py`：5 例（21 国目录 / 每国 84 张 / 命名规范 / 尺寸≤400KB / 全等级覆盖）
- **全量回归：135 passed**（原 130 + 新增 5）

## 五、待办（L8 豆包生成）

1. 用豆包 AI 批量生成 252 张 L8 金卡（提示词见 CSV）
2. ZIP 打包后运行 `python scripts/process_doubao_l8.py <zip路径>`
3. 完成后 L8 金卡自动落到 `client/public/assets/cards/{dir}/l8_{category}_001.png`，前端无需改动即自动生效

## 六、文件清单

新增：
- `scripts/gen_card_art.py`
- `scripts/process_doubao_l8.py`
- `game/tests/test_card_art.py`
- `client/public/assets/cards/{21 dirs}/`（1764 张 PNG）

修改：
- `client/src/composables/useBattleEngine.js`（新增 cardURL + COUNTRY_DIR）
- `client/src/views/CollectionView.vue`（卡图路径切换 + fallback）
