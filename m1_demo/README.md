# M1 Demo — 白迁共制 Demo

白迁卡牌游戏（M1）最小可运行 Demo，验证核心模块链路（卡池生成、对战引擎、段位系统、经济校验、投降惩罚、每日任务）。

---

## 目录结构

```
m1_demo/
├── app.py                  # Flask Demo（端口 5001）
├── mock_main_station.py    # 模拟主站（端口 5000）
├── card_pool.py            # 卡池生成（ATK=LV×12, HP=LV×8）
├── rank.py                 # 段位系统（6段，升降级）
├── battle_engine.py        # 5车道对战引擎
├── economy.py              # 经济校验
├── surrender.py            # 投降惩罚
├── tasks.py                # 每日任务
├── generate_placeholders.py # 占位卡图生成器
├── sim_battle.py           # 批量对战模拟
├── templates/
│   └── index.html          # 单页 Jinja2 模板
├── static/                  # 占位卡图（生成后）
├── tests/                  # pytest 测试套件
│   ├── conftest.py
│   ├── test_card_generator.py
│   ├── test_rank.py
│   ├── test_battle.py
│   ├── test_balance.py
│   ├── test_surrender.py
│   └── test_tasks.py
├── requirements.txt
└── README.md
```

---

## 快速启动（5 步）

```bash
cd m1_demo/

# 1. 安装依赖
pip install -r requirements.txt

# 2. 生成占位卡图（192×272，深灰+TNO 色）
python generate_placeholders.py
# ✅ 生成了 N 张占位图 → static/

# 3. 启动 mock 主站（端口 5000）
python mock_main_station.py
# [Mock Main Station] Running on http://localhost:5000

# 4. 启动 Demo（端口 5001，另开终端）
python app.py
# [M1 Demo] Running on http://localhost:5001

# 5. 打开浏览器 → http://localhost:5001
```

---

## 单元测试

```bash
cd m1_demo/
pytest tests/ -v --cov
```

**预期全部通过**（25+ 个测试用例）。

---

## 批量对战模拟

```bash
python sim_battle.py --games 1000 --seed 42
```

输出：胜率统计、经济校验结果。

---

## 生成占位图

```bash
python generate_placeholders.py
```

- 生成 L1-L8 × 12 兵种 = 96 张占位卡图
- 尺寸：192 × 272 像素
- 风格：深灰 `#1f1f23`，阵营蓝 `#4D8CD9`，金色 `#D9A341`

---

## 核心自查 Checklist

- [ ] **卡池**：ATK=LV×12, HP=LV×8，L1-L8 × 12 兵种，共 200-300 张
- [ ] **段位**：6 段位（新兵→元帅），升降级边界正确，分数不跌至 0 以下
- [ ] **对战**：5 车道，科技修正，ATK 相等比 HP，核弹直接胜利
- [ ] **经济**：余额预检码 4001（不足）/ 4003（超单笔上限）/ 4005（超硬上限）
- [ ] **任务**：4 项每日任务，每日奖励上限 50 万，不可重复领取

---

## 交付物清单

| 文件 | 说明 |
|------|------|
| `app.py` | Flask Demo，5001 端口，10 步路由闭环 |
| `mock_main_station.py` | 模拟主站，5000 端口，含幂等扣款 |
| `card_pool.py` | 卡池生成 + 保底抽卡 |
| `rank.py` | 段位分 + 升降级 |
| `battle_engine.py` | 5 车道对战引擎 |
| `economy.py` | 经济校验（预检层） |
| `surrender.py` | 投降惩罚 |
| `tasks.py` | 每日任务状态机 |
| `generate_placeholders.py` | Pillow 占位图生成器 |
| `sim_battle.py` | 批量对战模拟器 |
| `templates/index.html` | TNO 冷战军政风单页模板 |
| `tests/` | 6 个 pytest 测试文件 + conftest |
| `requirements.txt` | 依赖声明 |
| `README.md` | 本文档 |
