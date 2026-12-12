# -*- coding: utf-8 -*-
"""
2039 v2 卡牌分类总表（单一数据源）
=====================================
本文件是「卡牌归类表」的可执行版本：所有卡牌的
    数值预算 / 攻防偏向 / 关键词倾向 / 效果倾向 / 费用曲线 / 稀有度权重
都由这里的表格决定，cardpool.py 只负责按表落地。

分类维度：
    ① 权重档位（1.0~5.0）  → 费用区间与强度
    ② 种类（单位 / 指令 / 反制 / 总部）
    ③ 单位类型（步兵 / 坦克 / 火炮 / 战斗机 / 轰炸机 / 直升机）
    ④ 稀有度（精英 / 特殊 / 优秀 / 普通）
    ⑤ 国家等级（主国 / 盟国；副国已移除）

运行 `python -m game.core.cardclass` 会输出 Markdown 版分类总表。
"""

from . import rules as R

# ==================================================================
# ① 权重档位表
# ==================================================================
WEIGHT_TIER = {
    1.0: {"label": "早期",   "cost": [1, 1, 2, 2],      "power": 1,
          "budget_mul": 1.00, "op_cost": 1, "desc": "低费铺场，效果较弱"},
    2.0: {"label": "前中期", "cost": [2, 2, 3, 3, 4],   "power": 2,
          "budget_mul": 1.00, "op_cost": 1, "desc": "建立阵线"},
    3.0: {"label": "中期",   "cost": [3, 4, 4, 5, 5, 6], "power": 3,
          "budget_mul": 1.05, "op_cost": 1, "desc": "主力交战"},
    4.0: {"label": "中后期", "cost": [5, 5, 6, 6, 7, 8], "power": 4,
          "budget_mul": 1.10, "op_cost": 2, "desc": "重装与范围效果"},
    5.0: {"label": "后期",   "cost": [7, 8, 8, 9, 9, 10], "power": 5,
          "budget_mul": 1.15, "op_cost": 2, "desc": "终结手段"},
}

# ==================================================================
# ② 国家等级修正
# ==================================================================
TIER_STAT_BONUS = {R.TIER_MAIN: 0, R.TIER_ALLY: 1}

# 种类配比（按稀有度：精英绝大多数是单位）
KIND_UNIT_P = {"elite": 0.90, "special": 0.74, "limited": 0.62, "standard": 0.56}

# ==================================================================
# ②b 数值手感：以「白板表」为标尺，词条与效果折算掉身材
# ==================================================================
# 卡不是公式算出来的：先取同费同类型的白板身材当标尺，
# 稀有度往上加分，带的词条 / 效果按手感折掉一点身材。
# 关键词手感价（等效身材点数，参考 KARDS 玩家共识）
KEYWORD_VALUE = {
    R.KW_BLITZ: 2.5,        # 闪击：登场即动，最值钱
    R.KW_FURY: 2.5,         # 奋战：一回合两刀
    R.KW_GUARD: 2.0,        # 守护：护住相邻与总部
    R.KW_AMBUSH: 2.0,       # 伏击：反杀
    R.KW_MOBILIZE: 2.0,     # 动员：持续成长
    R.KW_ARMOR: 1.5,        # 重甲：按等级乘算
    R.KW_SHOCK: 1.5,        # 冲击：一次性免伤
    R.KW_SMOKE: 1.0,        # 烟幕：不可被攻击（美国「466 烟幕」实测只值 1 点身材）
    R.KW_MOUNTAIN: 1.0,     # 山地：要看队友数量才成长，只折 1 点
    # 下面两个不是词条（是效果触发词），这里保留折价只为老池身材折算不变：
    # 出卡时「部署 / 亡计」会被改写成等价效果脚本，身材按此价折算正好等价。
    R.KW_DESTRUCTION: 1.0,  # 亡计：死了才触发
    R.KW_DEPLOY: 0.5,       # 部署：进场一次性
}
# 效果脚本折价（部署 / 亡计 / 抽取 任一）
EFFECT_DISCOUNT = 1.5
# 词条总折价系数：KARDS 里高稀有度卡是「数值更高 + 还带词条」，
# 所以词条只折一半身材，剩下的由 rarity_bonus 补回来
KEYWORD_DISCOUNT_MUL = 0.5

# ==================================================================
# ③ 单位分类总表  —— 单位类型 × 稀有度
# ==================================================================
# 说明：单位类型只决定「数值」（stat_mod / atk_bias / rarity_bonus），
#      不再决定关键词与效果——关键词与效果统一来自下面的「按稀有度的公共池」，
#      生成时仅按该单位类型允许的关键词列表（rules.KW_ALLOWED_TYPES）过滤。
UNIT_CLASS = {
    R.UNIT_INFANTRY: {
        "role": "前线基石 —— 占场、守护、推进",
        "stat_mod": +2, "atk_bias": 0.50, "budget_mul": 1.00,
        "rarity_bonus": {"elite": +4, "special": +2, "limited": +1, "standard": 0},
    },
    R.UNIT_TANK: {
        "role": "装甲突击 —— 高攻、可移动后攻击",
        "stat_mod": 0, "atk_bias": 0.58, "budget_mul": 1.00,
        "rarity_bonus": {"elite": +4, "special": +2, "limited": +1, "standard": 0},
    },
    R.UNIT_ARTILLERY: {
        "role": "远程压制 —— 无视守护、攻击不受反击",
        "stat_mod": -3, "atk_bias": 0.70, "budget_mul": 1.00,
        "rarity_bonus": {"elite": +4, "special": +2, "limited": +1, "standard": 0},
    },
    R.UNIT_FIGHTER: {
        "role": "制空与拦截 —— 拦截轰炸机、反制空中威胁",
        "stat_mod": -2, "atk_bias": 0.55, "budget_mul": 1.00,
        "rarity_bonus": {"elite": +4, "special": +2, "limited": +1, "standard": 0},
    },
    R.UNIT_BOMBER: {
        "role": "战略打击 —— 高攻、无视守护、攻击不受反击",
        "stat_mod": -3, "atk_bias": 0.75, "budget_mul": 1.00,
        "rarity_bonus": {"elite": +5, "special": +3, "limited": +1, "standard": 0},
    },
    R.UNIT_HELICOPTER: {
        "role": "邻线压制 —— 攻击不受反击，但被攻击时仍反击",
        "stat_mod": -1, "atk_bias": 0.68, "budget_mul": 1.00,
        "rarity_bonus": {"elite": +4, "special": +2, "limited": +1, "standard": 0},
    },
}

# 关键词公共池（按稀有度，与单位类型无关；生成时再与该类型允许列表求交集）
# 注意：池里的 destruction 是历史遗留（亡计已改为效果触发词），
# 抽到后由 cardpool.split_ability_keywords 改写成「亡计：…」效果脚本，不再进词条位。
# 保留它是为了让随机序列与老卡池一致 —— 否则整个 656 张生成卡都会重新洗牌。
KEYWORD_POOL = {
    "elite":    [R.KW_BLITZ, R.KW_FURY, R.KW_GUARD, R.KW_SHOCK, R.KW_ARMOR,
                 R.KW_AMBUSH, R.KW_SMOKE, R.KW_MOBILIZE, R.KW_DESTRUCTION],
    "special":  [R.KW_BLITZ, R.KW_FURY, R.KW_GUARD, R.KW_SHOCK, R.KW_ARMOR,
                 R.KW_AMBUSH, R.KW_SMOKE, R.KW_MOBILIZE, R.KW_DESTRUCTION],
    "limited":  [R.KW_BLITZ, R.KW_FURY, R.KW_GUARD, R.KW_SHOCK, R.KW_ARMOR,
                 R.KW_AMBUSH, R.KW_SMOKE, R.KW_MOBILIZE],
    "standard": [R.KW_BLITZ, R.KW_FURY, R.KW_GUARD, R.KW_SHOCK, R.KW_ARMOR,
                 R.KW_AMBUSH, R.KW_SMOKE, R.KW_MOBILIZE],
}

# 效果脚本公共池（按稀有度，与单位类型无关）
EFFECT_POOL = {
    "elite":    ["deploy_draw", "deploy_buff", "deploy_damage", "deploy_if_buff",
                 "deploy_discard", "deploy_grant", "deploy_gain_slot",
                 "deploy_destroy_slot", "death_damage", "death_debuff", "death_area",
                 "death_gain_slot", "draw_kredits", "draw_gain_slot"],
    "special":  ["deploy_draw", "deploy_buff", "deploy_damage", "deploy_if_buff",
                 "deploy_discard", "deploy_grant", "deploy_gain_slot",
                 "deploy_destroy_slot", "death_damage", "death_debuff", "death_area",
                 "draw_kredits", "draw_gain_slot"],
    "limited":  ["deploy_draw", "deploy_buff", "deploy_damage", "deploy_if_buff",
                 "deploy_discard", "deploy_gain_slot", "death_damage", "death_debuff",
                 "draw_kredits", "draw_gain_slot"],
    "standard": ["deploy_draw", "deploy_buff", "deploy_damage", "deploy_if_buff",
                 "deploy_discard", "death_damage", "death_debuff", "draw_kredits"],
}

# 带效果脚本的概率（按稀有度，与单位类型无关）
EFF_RATE = {"elite": 1.00, "special": 0.72, "limited": 0.34, "standard": 0.14}


def eff_rate(rarity: str) -> float:
    return EFF_RATE.get(rarity, 0.2)

# 每个稀有度默认给几个关键词
KEYWORD_COUNT = {"elite": 2, "special": 2, "limited": 1, "standard": 1}


def keyword_count(rarity: str, rng) -> int:
    if rarity == "standard":
        return 1 if rng.random() < 0.45 else 0
    if rarity == "special":
        return rng.choice([1, 2])
    return KEYWORD_COUNT[rarity]


# ==================================================================
# ④ 指令分类总表
# ==================================================================
# param : 各权重下的效果参数   cost : 各权重下的费用   rar_w : 各稀有度的抽取权重
ORDER_CLASS = {
    "damage_unit": {
        "cat": "直接伤害", "target": "enemy_unit",
        "param": {1.0: 2, 2.0: 3, 3.0: 4, 4.0: 5, 5.0: 6},
        "cost":  {1.0: 2, 2.0: 3, 3.0: 4, 4.0: 5, 5.0: 6},
        "text": "对一个敌方单位造成 {p} 点伤害",
        "rar_w": {"elite": 1, "special": 3, "limited": 4, "standard": 5},
    },
    "damage_line": {
        "cat": "范围伤害", "target": "none",
        "param": {1.0: 1, 2.0: 1, 3.0: 2, 4.0: 2, 5.0: 3},
        "cost":  {1.0: 3, 2.0: 4, 3.0: 5, 4.0: 6, 5.0: 7},
        "text": "对前线所有敌方单位各造成 {p} 点伤害",
        "rar_w": {"elite": 3, "special": 3, "limited": 2, "standard": 1},
    },
    "destroy_unit": {
        "cat": "硬解场", "target": "enemy_unit",
        "param": {1.0: 0, 2.0: 0, 3.0: 0, 4.0: 0, 5.0: 0},
        "cost":  {1.0: 6, 2.0: 7, 3.0: 8, 4.0: 9, 5.0: 10},
        "text": "消灭一个敌方单位",
        "rar_w": {"elite": 5, "special": 3, "limited": 1, "standard": 0},
    },
    "buff_unit": {
        "cat": "增益", "target": "friendly_unit",
        "param": {1.0: 1, 2.0: 2, 3.0: 2, 4.0: 3, 5.0: 3},
        "cost":  {1.0: 1, 2.0: 2, 3.0: 3, 4.0: 4, 5.0: 4},
        "text": "使一个友方单位获得 +{p}/+{p}",
        "rar_w": {"elite": 1, "special": 3, "limited": 4, "standard": 5},
    },
    "draw": {
        "cat": "过牌", "target": "none",
        "param": {1.0: 1, 2.0: 2, 3.0: 2, 4.0: 3, 5.0: 3},
        "cost":  {1.0: 1, 2.0: 2, 3.0: 3, 4.0: 4, 5.0: 4},
        "text": "抽 {p} 张牌",
        "rar_w": {"elite": 2, "special": 3, "limited": 4, "standard": 4},
    },
    "gain_kredits": {
        "cat": "临时指挥点", "target": "none",
        "param": {1.0: 2, 2.0: 3, 3.0: 3, 4.0: 4, 5.0: 4},
        "cost":  {1.0: 1, 2.0: 2, 3.0: 2, 4.0: 3, 5.0: 3},
        "text": "本回合临时获得 {p} 点指挥点",
        "rar_w": {"elite": 1, "special": 2, "limited": 3, "standard": 4},
    },
    "gain_slot": {
        "cat": "指挥点槽·扩张", "target": "none",
        # 跳 1 槽约 2 费（对齐 KARDS「战时美利坚」3 费 1 槽 + 附加收益的定价，这里纯跳费更便宜）
        "param": {1.0: 1, 2.0: 1, 3.0: 1, 4.0: 1, 5.0: 1},
        "cost":  {1.0: 2, 2.0: 2, 3.0: 2, 4.0: 2, 5.0: 3},
        "text": "获得 {p} 个指挥点槽：本局你的指挥点上限永久 +{p}（最高 12），并立即补满至新上限",
        "rar_w": {"elite": 5, "special": 4, "limited": 3, "standard": 1},
    },
    "destroy_slot": {
        "cat": "指挥点槽·破坏", "target": "none",
        # 干扰手段：让对手下回合少 1 点；高权重可一次炸 2 槽
        "param": {1.0: 1, 2.0: 1, 3.0: 1, 4.0: 1, 5.0: 2},
        "cost":  {1.0: 2, 2.0: 3, 3.0: 3, 4.0: 4, 5.0: 6},
        "text": "摧毁敌方 {p} 个指挥点槽：敌方的指挥点上限永久 -{p}，其当前指挥点一并削减",
        "rar_w": {"elite": 5, "special": 4, "limited": 2, "standard": 0},
    },
    "heal_hq": {
        "cat": "总部续航", "target": "none",
        "param": {1.0: 4, 2.0: 5, 3.0: 6, 4.0: 8, 5.0: 10},
        "cost":  {1.0: 2, 2.0: 3, 3.0: 3, 4.0: 4, 5.0: 5},
        "text": "我方总部恢复 {p} 点防御力",
        "rar_w": {"elite": 2, "special": 3, "limited": 4, "standard": 4},
    },
    "damage_hq": {
        "cat": "直击总部", "target": "none",
        "param": {1.0: 2, 2.0: 3, 3.0: 4, 4.0: 5, 5.0: 6},
        "cost":  {1.0: 3, 2.0: 4, 3.0: 5, 4.0: 6, 5.0: 7},
        "text": "对敌方总部造成 {p} 点伤害",
        "rar_w": {"elite": 4, "special": 3, "limited": 2, "standard": 1},
    },
    "return_hand": {
        "cat": "软解场", "target": "enemy_unit",
        "param": {1.0: 0, 2.0: 0, 3.0: 0, 4.0: 0, 5.0: 0},
        "cost":  {1.0: 3, 2.0: 4, 3.0: 4, 4.0: 5, 5.0: 6},
        "text": "使一个敌方单位返回其所有者手牌",
        "rar_w": {"elite": 3, "special": 3, "limited": 3, "standard": 2},
    },
    "suppress": {
        "cat": "控制", "target": "enemy_unit",
        "param": {1.0: 0, 2.0: 0, 3.0: 0, 4.0: 0, 5.0: 0},
        "cost":  {1.0: 2, 2.0: 3, 3.0: 3, 4.0: 4, 5.0: 5},
        "text": "压制一个敌方单位（下回合无法行动）",
        "rar_w": {"elite": 1, "special": 2, "limited": 3, "standard": 4},
    },
}

# ==================================================================
# ⑤ 反制分类总表
# ==================================================================
COUNTER_CLASS = {
    "enemy_attack": {
        "cat": "反击反制",
        "param": {1.0: 1, 2.0: 2, 3.0: 2, 4.0: 3, 5.0: 3},
        "cost":  {1.0: 2, 2.0: 3, 3.0: 3, 4.0: 4, 5.0: 4},
        "desc": "敌方单位发起攻击时",
        "text": "对攻击的敌方单位造成 {p} 点伤害",
    },
    "enemy_order": {
        "cat": "指令反制",
        "param": {1.0: 0, 2.0: 0, 3.0: 0, 4.0: 0, 5.0: 0},
        "cost":  {1.0: 3, 2.0: 3, 3.0: 4, 4.0: 4, 5.0: 5},
        "desc": "敌方使用指令时",
        "text": "抵消该指令并抽 1 张牌",
    },
    "enemy_deploy": {
        "cat": "部署反制",
        "param": {1.0: 1, 2.0: 2, 3.0: 2, 4.0: 3, 5.0: 3},
        "cost":  {1.0: 2, 2.0: 3, 3.0: 3, 4.0: 4, 5.0: 4},
        "desc": "敌方部署单位时",
        "text": "对该单位造成 {p} 点伤害",
    },
}

# ==================================================================
# ⑥ 效果脚本构造器（单位用）
# ==================================================================
def _b_deploy_draw(w, rng, rarity):
    n = 1 if w <= 3 else 2
    return "deploy", [{"op": "draw", "n": n, "side": "self"}]


def _b_deploy_buff(w, rng, rarity):
    return "deploy", [{"op": "buff", "target": "self",
                       "atk": 1 + (w >= 4), "hp": 1 + (w >= 3) + (w >= 5)}]


def _b_deploy_damage(w, rng, rarity):
    return "deploy", [{"op": "damage", "target": {"of": "enemies", "pick": "random"},
                       "value": max(1, (w + 1) // 2)}]


def _b_deploy_if_buff(w, rng, rarity):
    return "deploy", [{"op": "if",
                       "cond": {"scope": "allies", "field": "atk", "op": "<=", "value": 2 + w},
                       "then": [{"op": "buff", "target": "self", "atk": 1, "hp": 2}]}]


def _b_deploy_if_discard(w, rng, rarity):
    return "deploy", [{"op": "if",
                       "cond": {"scope": "enemies", "field": "unit_type", "op": "==",
                                "value": rng.choice(R.UNIT_TYPE_LIST)},
                       "then": [{"op": "discard_random", "n": 1, "side": "enemy"}]}]


def _b_deploy_discard(w, rng, rarity):
    return "deploy", [{"op": "discard_random", "n": 1, "side": "enemy"}]


def _b_deploy_grant(w, rng, rarity):
    return "deploy", [{"op": "grant", "where": "deck_top_unit", "trigger": "draw",
                       "steps": [{"op": "draw", "n": 1, "side": "self"}]}]


def _b_deploy_gain_slot(w, rng, rarity):
    """指挥点槽扩张（「跳费」是简称，卡面展开写完整效果）"""
    return "deploy", [{"op": "gain_slot", "n": 1 + (w >= 5 and rarity in ("elite", "special")),
                       "side": "self"}]


def _b_deploy_destroy_slot(w, rng, rarity):
    """指挥点槽破坏（「炸槽」是简称，卡面展开写完整效果）"""
    return "deploy", [{"op": "destroy_slot", "n": 1 + (w >= 4 and rarity == "elite"),
                       "side": "enemy"}]


def _b_death_damage(w, rng, rarity):
    return "death", [{"op": "damage", "target": {"of": "enemies", "pick": "random"},
                      "value": max(1, w // 2 + 1)}]


def _b_death_debuff(w, rng, rarity):
    return "death", [{"op": "debuff", "target": {"of": "enemies", "pick": "random"},
                      "atk": 1, "hp": 1}]


def _b_death_area(w, rng, rarity):
    return "death", [{"op": "damage", "target": {"of": "enemies", "pick": "all"}, "value": 1}]


def _b_death_gain_slot(w, rng, rarity):
    return "death", [{"op": "gain_slot", "n": 1, "side": "self"}]


def _b_draw_kredits(w, rng, rarity):
    return "draw", [{"op": "gain_kredits", "n": 1}]


def _b_draw_gain_slot(w, rng, rarity):
    return "draw", [{"op": "gain_slot", "n": 1, "side": "self"}]


def _b_draw_buff(w, rng, rarity):
    return "draw", [{"op": "buff", "target": "self", "atk": 1, "hp": 1}]


EFFECT_BUILDERS = {
    "deploy_draw": _b_deploy_draw,
    "deploy_buff": _b_deploy_buff,
    "deploy_damage": _b_deploy_damage,
    "deploy_if_buff": _b_deploy_if_buff,
    "deploy_if_discard": _b_deploy_if_discard,
    "deploy_discard": _b_deploy_discard,
    "deploy_grant": _b_deploy_grant,
    "deploy_gain_slot": _b_deploy_gain_slot,
    "deploy_destroy_slot": _b_deploy_destroy_slot,
    "death_damage": _b_death_damage,
    "death_debuff": _b_death_debuff,
    "death_area": _b_death_area,
    "death_gain_slot": _b_death_gain_slot,
    "draw_kredits": _b_draw_kredits,
    "draw_gain_slot": _b_draw_gain_slot,
    "draw_buff": _b_draw_buff,
}

EFFECT_LABEL = {
    "deploy_draw": "部署·抽牌", "deploy_buff": "部署·自身强化",
    "deploy_damage": "部署·直伤", "deploy_if_buff": "部署·条件强化",
    "deploy_if_discard": "部署·条件弃牌", "deploy_discard": "部署·弃牌",
    "deploy_grant": "部署·授予卡组顶效果", "deploy_gain_slot": "部署·扩张指挥点槽",
    "deploy_destroy_slot": "部署·破坏敌方指挥点槽", "death_damage": "亡计·直伤",
    "death_debuff": "亡计·削弱", "death_area": "亡计·群体伤害",
    "death_gain_slot": "亡计·扩张指挥点槽", "draw_kredits": "抽取·临时指挥点",
    "draw_gain_slot": "抽取·扩张指挥点槽", "draw_buff": "抽取·强化",
}


# ==================================================================
# ⑦ 报告：把分类总表渲染为 Markdown
# ==================================================================
def _kw_names(kws) -> str:
    return "、".join(R.KW_NAME[k] for k in kws)


def _eff_names(keys) -> str:
    return "、".join(EFFECT_LABEL.get(k, k) for k in keys)


def report_markdown(pool=None) -> str:
    """生成可读的「卡牌分类总表」Markdown（pool 可为 list 或 {id: card}）"""
    from collections import Counter
    if isinstance(pool, dict):
        pool = list(pool.values())
    cnt = {}
    if pool:
        for c in pool:
            if c["kind"] == R.KIND_HQ:
                continue
            if c["kind"] == R.KIND_UNIT:
                key = ("unit", c["unit_type"], c["rarity"])
            elif c["kind"] == R.KIND_ORDER:
                key = ("order", (c.get("order_effect") or {}).get("key"), c["rarity"])
            elif c["kind"] == R.KIND_COUNTER:
                key = ("counter", (c.get("cm_trigger") or {}).get("key"), c["rarity"])
            else:
                continue
            cnt[key] = cnt.get(key, 0) + 1

    L = []
    A = L.append
    A("# 2039 v2 卡牌分类总表\n")
    A("> 本表由 `game/core/cardclass.py` 生成，卡池生成器的数值与效果完全读表落地。\n")

    A("## 一、权重档位\n")
    A("| 权重 | 定位 | 费用区间 | 数值系数 | 行动费 | 说明 |")
    A("|---|---|---|---|---|---|")
    for w in R.WEIGHTS:
        t = WEIGHT_TIER[w]
        A(f"| {w:.1f} | {t['label']} | {min(t['cost'])}–{max(t['cost'])} | "
          f"×{t['budget_mul']:.2f} | {t['op_cost']} | {t['desc']} |")

    A("\n## 二、稀有度与卡组上限\n")
    A("| 稀有度 | 卡组同名上限 | 主国 | 盟国 | 卡包每张概率 |")
    A("|---|---|---|---|---|")
    from . import progression as P
    from . import countries as C
    for rk in R.RARITY_ORDER:
        bn = C.nation_rarity_count(R.TIER_MAIN)[rk]
        al = C.nation_rarity_count(R.TIER_ALLY)[rk]
        A(f"| {R.rarity_name(rk)} | {R.max_copies(rk)} | {bn} | {al} | "
          f"{P.PACK_ODDS[3.0][rk] * 100:.0f}% |")

    A("\n## 三、单位卡数值表（单位类型只决定数值）\n")
    A("| 单位类型 | 定位 | 数值修正 | 攻防偏向 | 稀有度 | 额外预算 | 带效果率 | 实际张数 |")
    A("|---|---|---|---|---|---|---|---|")
    for ut in R.UNIT_TYPE_LIST:
        cl = UNIT_CLASS[ut]
        nm = R.unit_type_name(ut)
        for i, rk in enumerate(R.RARITY_ORDER):
            n = sum(v for k, v in cnt.items() if k[0] == "unit" and k[1] == ut and k[2] == rk)
            A(f"| {nm if i == 0 else ''} | {cl['role'] if i == 0 else ''} | "
              f"{cl['stat_mod'] if i == 0 else ''} | {cl['atk_bias'] if i == 0 else ''} | "
              f"{R.rarity_name(rk)} | {cl['rarity_bonus'][rk]:+d} | "
              f"{EFF_RATE[rk] * 100:.0f}% | {n} |")

    A("\n### 关键词公共池（按稀有度，与单位类型无关）\n")
    A("| 稀有度 | 关键词池 |")
    A("|---|---|")
    for rk in R.RARITY_ORDER:
        A(f"| {R.rarity_name(rk)} | {_kw_names(KEYWORD_POOL[rk])} |")
    A("\n> 生成时与该单位类型允许的关键词列表（`rules.KW_ALLOWED_TYPES`）求交集后再抽取。\n")

    A("\n### 效果脚本公共池（按稀有度，与单位类型无关）\n")
    A("| 稀有度 | 效果池 |")
    A("|---|---|")
    for rk in R.RARITY_ORDER:
        A(f"| {R.rarity_name(rk)} | {_eff_names(EFFECT_POOL[rk])} |")

    A("\n## 四、指令卡分类表\n")
    A("| 类别 | 效果 | 参数(W1→W5) | 费用(W1→W5) | 精英权重 | 特殊 | 优秀 | 普通 | 实际张数 |")
    A("|---|---|---|---|---|---|---|---|---|")
    for key, cl in ORDER_CLASS.items():
        n = sum(v for k, v in cnt.items() if k[0] == "order" and k[1] == key)
        ps = f"{cl['param'][1.0]}→{cl['param'][5.0]}"
        cs = f"{cl['cost'][1.0]}→{cl['cost'][5.0]}"
        rw = cl["rar_w"]
        A(f"| {cl['cat']} | {cl['text'].format(p='{p}')} | {ps} | {cs} | "
          f"{rw['elite']} | {rw['special']} | {rw['limited']} | {rw['standard']} | {n} |")
    A(f"\n指令卡合计 **{sum(v for k, v in cnt.items() if k[0] == 'order')}** 张。")

    A("\n## 五、反制卡分类表\n")
    A("| 类别 | 触发 | 效果 | 参数(W1→W5) | 费用(W1→W5) | 实际张数 |")
    A("|---|---|---|---|---|---|")
    for key, cl in COUNTER_CLASS.items():
        n = sum(v for k, v in cnt.items() if k[0] == "counter" and k[1] == key)
        A(f"| {cl['cat']} | {cl['desc']} | {cl['text'].format(p='{p}')} | "
          f"{cl['param'][1.0]}→{cl['param'][5.0]} | {cl['cost'][1.0]}→{cl['cost'][5.0]} | {n} |")
    A(f"\n反制卡合计 **{sum(v for k, v in cnt.items() if k[0] == 'counter')}** 张。")

    A("\n## 六、效果脚本清单\n")
    A("| 脚本 | 触发器 | 说明 |")
    A("|---|---|---|")
    for k, fn in EFFECT_BUILDERS.items():
        tr, _ = fn(3, __import__("random").Random(0), "limited")
        A(f"| {EFFECT_LABEL.get(k, k)} | {tr} | {_} |".replace("{", "'{'").replace("}", "'}'"))

    if pool:
        from collections import Counter as _C
        kc = _C(c["kind"] for c in pool)
        rc = _C(c["rarity"] for c in pool)
        ec = _C()
        for c in pool:
            for s in c.get("effects", []) or []:
                ec[s["trigger"]] += 1
        A("\n## 七、卡池实际统计\n")
        A(f"- 总卡数：**{len(pool)}**（含 {kc.get(R.KIND_HQ, 0)} 张总部）")
        A(f"- 按种类：单位 {kc.get(R.KIND_UNIT, 0)} / 指令 {kc.get(R.KIND_ORDER, 0)} / "
          f"反制 {kc.get(R.KIND_COUNTER, 0)}")
        A(f"- 按稀有度：" + " / ".join(f"{R.rarity_name(r)} {rc.get(r, 0)}"
                                    for r in R.RARITY_ORDER))
        A(f"- 带效果脚本：{sum(1 for c in pool if c.get('effects'))} 张（"
          + " / ".join(f"{k} {v}" for k, v in ec.items()) + "）")
    return "\n".join(L)


def build_report(path: str = None) -> str:
    """生成并（可选）写入分类总表 Markdown"""
    from . import deck as D
    import os
    if path is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "..", "data", "cards_v2.json")
    pool = D.load_pool() if os.path.exists(path) else None
    return report_markdown(pool)


if __name__ == "__main__":
    print(build_report())
