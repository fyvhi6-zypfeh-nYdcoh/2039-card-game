# -*- coding: utf-8 -*-
"""
2039 v2 核心规则常量
=============================
大改要点（对应需求 1~4）：
  1. 稀有度四级：精英 / 特殊 / 优秀 / 普通，卡组同名上限 1 / 2 / 3 / 4
     去掉研发(tech tree)，改为「权重」(weight) 1.0 ~ 5.0
  2. 国家两分类：主国 / 盟国，各自稀有度卡数不同（副国已整体移除）
  3. 卡包按权重解锁，研发点由对战获得
  4. 对战 KARDS 化，单位类型在 KARDS 五类基础上新增「直升机」
"""

# ---------------------------------------------------------------- 稀有度
RARITY_ORDER = ["elite", "special", "limited", "standard"]

RARITY = {
    "elite":    {"key": "elite",    "name": "精英", "max_copies": 1, "rank": 4},
    "special":  {"key": "special",  "name": "特殊", "max_copies": 2, "rank": 3},
    "limited":  {"key": "limited",  "name": "优秀", "max_copies": 3, "rank": 2},
    "standard": {"key": "standard", "name": "普通", "max_copies": 4, "rank": 1},
}


def rarity_name(key: str) -> str:
    return RARITY[key]["name"]


def max_copies(rarity: str) -> int:
    """同名卡在卡组中的可携带上限"""
    return RARITY[rarity]["max_copies"]


# ---------------------------------------------------------------- 权重
WEIGHTS = [1.0, 2.0, 3.0, 4.0, 5.0]


def weight_label(w: float) -> str:
    return f"权重{w:.1f}"


# ---------------------------------------------------------------- 国家分级
TIER_MAIN = "main"    # 主国
TIER_ALLY = "ally"    # 盟国
TIER_MINOR = "minor"  # 历史常量：副国已整体移除，仅为识别旧存档保留

TIER_NAME = {TIER_MAIN: "主国", TIER_ALLY: "盟国"}

# 每个等级的「每权重」稀有度配额（见 countries.py 汇总）
MAIN_PER_WEIGHT = {"elite": 1, "special": 2, "limited": 3, "standard": 4}   # 10/权重
ALLY_PER_WEIGHT = {
    1.0: {"special": 1, "limited": 1, "standard": 3},
    2.0: {"special": 1, "limited": 1, "standard": 3},
    3.0: {"special": 1, "limited": 2, "standard": 2},
    4.0: {"special": 1, "limited": 2, "standard": 2},
    5.0: {"special": 1, "limited": 2, "standard": 2},
}

# ---------------------------------------------------------------- 卡组规则
DECK_SIZE = 40          # 战斗卡 40 张（总部 1 张另计，便于对齐 20/15/5 配比）
DECK_MAIN_MIN = 20      # 主国卡下限
DECK_ALLY_MAX = 15      # 盟国卡上限（合计）
DECK_OTHER_NATIONS = 2  # 除主国外最多带 2 个国家（均为盟国）
HQ_DEFENSE = 20
HAND_LIMIT = 9
KREDIT_CAP = 12

# ---------------------------------------------------------------- 指挥点槽（跳费 / 炸槽）
SLOT_CAP = KREDIT_CAP       # 槽位上限（与指挥点上限一致）
SLOT_MIN = 0                # 槽位下限，降到 0 后该回合无法行动
RAMP_MAX_PER_CARD = 2       # 单卡跳费上限
BREAK_MAX_PER_CARD = 2      # 单卡炸槽上限
LINE_CAPACITY = 5       # 每条阵线最多 5 张（含总部）
START_HAND_FIRST = 4
START_HAND_SECOND = 5

# ---------------------------------------------------------------- 卡牌种类
KIND_UNIT = "unit"
KIND_ORDER = "order"
KIND_COUNTER = "countermeasure"
KIND_HQ = "hq"

KIND_NAME = {
    KIND_UNIT: "单位",
    KIND_ORDER: "指令",
    KIND_COUNTER: "反制",
    KIND_HQ: "总部",
}

# ---------------------------------------------------------------- 单位类型
UNIT_INFANTRY = "infantry"
UNIT_TANK = "tank"
UNIT_ARTILLERY = "artillery"
UNIT_FIGHTER = "fighter"
UNIT_BOMBER = "bomber"
UNIT_HELICOPTER = "helicopter"   # ★ 2039 新增

UNIT_TYPES = {
    UNIT_INFANTRY: {
        "key": UNIT_INFANTRY, "name": "步兵", "icon": "🪖",
        "adjacent_only": True,     # 只能攻击相邻阵线
        "no_counter_taken": False,  # 攻击时会受反击伤害
        "no_counter_dealt": False,  # 被攻击时会造成反击伤害
        "ignores_guard": False,
        "can_hit_hq": True,         # 需位于前线
        "interceptable": False,     # 不会被战斗机拦截
        "stat_mod": +2, "atk_bias": 0.50,
        "desc": "只能攻击相邻阵线的敌人；每回合只能行动一次（移动或攻击）。",
    },
    UNIT_TANK: {
        "key": UNIT_TANK, "name": "坦克", "icon": "🛡",
        "adjacent_only": True, "no_counter_taken": False, "no_counter_dealt": False,
        "ignores_guard": False, "can_hit_hq": True, "interceptable": False,
        "stat_mod": 0, "atk_bias": 0.58, "move_and_attack": True,
        "desc": "可在同一回合移动并攻击（顺序不限）；只能攻击相邻阵线的敌人。",
    },
    UNIT_ARTILLERY: {
        "key": UNIT_ARTILLERY, "name": "火炮", "icon": "💥",
        "adjacent_only": False, "no_counter_taken": True, "no_counter_dealt": False,
        "ignores_guard": True, "can_hit_hq": True, "interceptable": False,
        "stat_mod": -3, "atk_bias": 0.70,
        "desc": "可攻击任意阵线的敌人；攻击时不受反击伤害，且无视「守护」。",
    },
    UNIT_FIGHTER: {
        "key": UNIT_FIGHTER, "name": "战斗机", "icon": "✈",
        "adjacent_only": False, "no_counter_taken": False, "no_counter_dealt": False,
        "ignores_guard": False, "can_hit_hq": True, "interceptable": False,
        "stat_mod": -2, "atk_bias": 0.55,
        "desc": "可攻击任意阵线的敌人；可拦截轰炸机——同阵线有我方战斗机时，敌方轰炸机无法攻击该阵线其他目标。",
    },
    UNIT_BOMBER: {
        "key": UNIT_BOMBER, "name": "轰炸机", "icon": "🛩",
        "adjacent_only": False, "no_counter_taken": True, "no_counter_dealt": True,
        "ignores_guard": True, "can_hit_hq": True, "interceptable": True,
        "stat_mod": -3, "atk_bias": 0.75,
        "desc": "可攻击任意阵线的敌人；攻击时不受反击伤害（战斗机除外），被攻击时不造成反击伤害，无视「守护」；目标阵线有敌方战斗机时无法攻击其他目标。",
    },
    UNIT_HELICOPTER: {
        "key": UNIT_HELICOPTER, "name": "直升机", "icon": "🚁",
        "adjacent_only": True, "no_counter_taken": True, "no_counter_dealt": False,
        "ignores_guard": False, "can_hit_hq": True, "interceptable": False,
        "stat_mod": -1, "atk_bias": 0.68,
        "desc": "★2039新增：只能攻击相邻阵线的敌人；攻击时不受反击伤害；与轰炸机不同——被攻击时仍会造成反击伤害。",
    },
}

UNIT_TYPE_LIST = [UNIT_INFANTRY, UNIT_TANK, UNIT_ARTILLERY,
                  UNIT_FIGHTER, UNIT_BOMBER, UNIT_HELICOPTER]

# ---------------------------------------------------------------- 兵种分类（陆军 / 空军）
# 「消灭所有陆军」一类效果用它：步兵 / 坦克 / 火炮 = 陆军；战斗机 / 轰炸机 / 直升机 = 空军。
UNIT_CATEGORY = {
    UNIT_INFANTRY: "land", UNIT_TANK: "land", UNIT_ARTILLERY: "land",
    UNIT_FIGHTER: "air", UNIT_BOMBER: "air", UNIT_HELICOPTER: "air",
}
CATEGORY_NAME = {"land": "陆军", "air": "空军"}


def category_of(unit_type) -> str:
    return UNIT_CATEGORY.get(unit_type, "land")

# ---------------------------------------------------------------- 吨位分档
# 「开发一张白迁轻型坦克」一类效果用：按费用把单位分成轻型 / 中型 / 重型。
WEIGHT_CLASS = {
    "light":  {"name": "轻型", "lo": 0, "hi": 2},
    "medium": {"name": "中型", "lo": 3, "hi": 5},
    "heavy":  {"name": "重型", "lo": 6, "hi": 99},
}


def weight_class_of(cost) -> str:
    """费用 → 吨位分档（轻型 ≤2 / 中型 3~5 / 重型 ≥6）"""
    c = int(cost or 0)
    for key, w in WEIGHT_CLASS.items():
        if w["lo"] <= c <= w["hi"]:
            return key
    return "heavy"


def weight_class_name(key: str) -> str:
    return WEIGHT_CLASS.get(key, {}).get("name", key)


def unit_type_name(key: str) -> str:
    return UNIT_TYPES[key]["name"]


# ---------------------------------------------------------------- 词条
# 【词条】= 单位自带、静态常驻的标签（写在一行里，带徽标）。
# 注意：「部署 / 亡计 / 抽取 / 抉择」不是词条，它们是【效果触发词】
#       （见下面的 ABILITY_TERMS）：卡面上写成「触发词：具体效果」，
#       属于效果的一部分，和「部署」同一种东西。
KW_BLITZ = "blitz"              # 闪击
KW_FURY = "fury"                # 奋战
KW_GUARD = "guard"              # 守护
KW_SMOKE = "smokescreen"        # 烟幕
KW_AMBUSH = "ambush"            # 伏击
KW_ARMOR = "heavy_armor"        # 重甲
KW_SHOCK = "shock"              # 冲击
KW_MOBILIZE = "mobilization"    # 动员
KW_IMMUNE = "immune"            # 免疫（不给单位自带，只由效果临时授予）
KW_MOUNTAIN = "mountain"        # 山地（不进随机词条池，只由卡名带「山地」或效果授予）

# 词条定义已按 KARDS 官网（kards.com/zh/new-player-support、zh/vocabulary）
# 与 KARDS Wiki（kards.fandom.com「词条」页）核实完善，2026-11-28。
# 注：本项目个别词条做了简化实现（见各 desc 末尾「本项目」标注），卡面与实战保持一致。
KEYWORDS = {
    KW_BLITZ:       {"name": "闪击", "desc": "单位在登场（部署/召唤）的同一回合即可行动（移动或攻击）。官方规则中同回合不能既移动又攻击，坦克或卡面注明「可同一回合移动并攻击」者除外；本项目闪击单位每回合可移动一次并攻击一次。"},
    KW_FURY:        {"name": "奋战", "desc": "单位每回合可以攻击两次，每次攻击都要支付卡面标注的行动费用（KARDS 官网原文）。"},
    KW_GUARD:       {"name": "守护", "desc": "相邻的非守护单位和总部无法被轰炸机、火炮以外的敌军攻击，也可守护总部；守护单位之间不能互相守护，守护单位无法获得烟幕。"},
    KW_SMOKE:       {"name": "烟幕", "desc": "单位或总部在自身移动或攻击前无法被敌方单位攻击，移动或攻击后失去烟幕；守护单位、前线单位、战斗机不能具有烟幕。烟幕仍会受到指令、单位部署、亡计等其他来源的伤害或效果。"},
    KW_AMBUSH:      {"name": "伏击", "desc": "每回合首次被攻击时先造成反击伤害；若敌方单位因此被消灭则无法造成伤害。伏击在首次被攻击后消失，于该单位所有者的下个回合开始时重新添加；可用小单位、轰炸机或火炮先手破除。"},
    KW_ARMOR:       {"name": "重甲", "desc": "拥有重甲 X 时，受到的对战伤害减少 X（X 为卡面数字，最多 3）。只对对战伤害有效，对指令、部署、亡计及其他卡牌效果造成的伤害无效。"},
    KW_SHOCK:       {"name": "冲击", "desc": "单位首次攻击时被攻击单位不造成反击伤害（攻击伏击单位同样不受反击）。攻击一个单位后移除冲击，攻击总部不会移除。"},
    KW_MOBILIZE:    {"name": "动员", "desc": "单位在己方回合开始时获得 +1/+1；受到伤害后失去动员。"},
    KW_IMMUNE:      {"name": "免疫", "desc": "单位或总部处于免疫状态时不受到任何伤害，也不会被敌方指令与敌方效果指向；但免疫单位仍可被「消灭」类效果移除。通常持续到回合结束。"},
    KW_MOUNTAIN:    {"name": "山地", "desc": "山地单位部署或加入战场时，友方场上每有一个其他山地单位，本单位获得一次 +1/+1。"},
}

# ---------------------------------------------------------------- 效果触发词
# 不是词条：不进词条徽标行，不算「关键词」，战斗里也不被豁免（效果照常生效）。
# 它们在卡面上只有一个作用 —— 交代「这段效果什么时候结算」，
# 后面跟的那句话才是效果本体，和「部署：抽 1 张牌」完全同构。
KW_DEPLOY = "deploy"            # 历史值：早期生成池曾把「部署」当词条抽
KW_DESTRUCTION = "destruction"  # 历史值：早期生成池曾把「亡计」当词条抽

ABILITY_TERMS = {
    "deploy":  {"name": "部署", "desc": "单位进入阵线的那一刻触发一次（召唤入场也算）。"},
    "death":   {"name": "亡计", "desc": "本单位被消灭的那一刻触发一次。"},
    "draw":    {"name": "抽取", "desc": "这张牌被抽到手牌时触发。"},
    "choice":  {"name": "抉择", "desc": "打出时从卡面列出的多个模式里选一个，只结算所选的这一个。"},
    "attack":  {"name": "攻击时", "desc": "本单位发起攻击的那一刻触发。"},
    "attack_kill": {"name": "击杀", "desc": "本单位消灭目标后触发。"},
    "attack_hq": {"name": "本单位攻击敌方总部时",
                  "desc": "本单位以敌方总部为目标发起攻击的那一刻触发。"},
    "attacked": {"name": "本单位被攻击时", "desc": "本单位被攻击（还没结算伤害）时触发。"},
    "damaged": {"name": "本单位受伤时",
                "desc": "本单位受到伤害且未被其消灭时触发（反击、指令、召集落空等一切伤害都算）。"},
    "targeted_by_order": {"name": "本单位被敌方指令指向时",
                          "desc": "敌方指令选中本单位时触发（先于指令效果结算）。"},
    "turn_start": {"name": "回合开始时", "desc": "我方回合开始的一瞬间触发，早于恢复指挥点与抽牌。"},
    "turn_end":   {"name": "回合结束时", "desc": "我方点击结束回合后的一瞬间触发，早于交给对手。"},
    "slot_gain":  {"name": "获得指挥点槽时", "desc": "我方获得指挥点槽时触发。"},
    "move_front": {"name": "友方单位移至前线时", "desc": "友方单位移动进前线时触发。"},
    "ally_deploy": {"name": "友方单位部署时", "desc": "任意友方单位部署时触发（不含自己上场那一次）。"},
    "ally_add":   {"name": "友方单位被加入阵线时", "desc": "友方单位被部署或召唤加入阵线时触发。"},
    "enemy_draw": {"name": "敌方抽牌时", "desc": "这张牌在手中时，对手每抽 1 张牌触发一次。"},
    "use":        {"name": "使用", "desc": "这张牌被打出的那一刻触发。"},
}

# 只有这 8 个是真词条；KW_NAME 额外收录「部署 / 亡计」两个历史标签，
# 供老卡文本与报表沿用（它们永远不会出现在 keywords 字段里）。
KW_NAME = {k: v["name"] for k, v in KEYWORDS.items()}
KW_NAME[KW_DEPLOY] = "部署"
KW_NAME[KW_DESTRUCTION] = "亡计"


# ---------------------------------------------------------------- 术语：战斗
# 「战斗」不是关键词，也不是单位类型，而是一个【结算术语】。
# 定义：纯互打 —— 双方同时互相造成伤害，仅无视【词条】与【单位类型】，
#       【效果】照常生效。
FIGHT_TERM = {
    "name": "战斗",
    "short": "纯互打",
    "desc": "双方同时互相造成伤害。战斗只无视双方的【词条】与【单位类型】，"
            "一切【效果】照常生效。",
    "points": [
        "不受【词条】影响：伏击不先手、冲击照吃反击、烟幕可被拉入战斗、重甲不减伤、"
        "动员不减身材，守护 / 奋战 / 闪击一律不参与。",
        "不受【单位类型】影响：无视邻线限制、无视火炮 / 轰炸机 / 直升机的反击免疫、"
        "无视战斗机对轰炸机的拦截，一律互打互吃。",
        "【效果】照常生效：光环伤害加成、卡面伤害倍率（如「对总部和陆军伤害翻倍」）"
        "照常计算；「部署 / 亡计 / 攻击时 / 被消灭时」这类效果触发词照常触发 ——"
        "它们属于效果，不是词条。",
        "同时结算：先各自扣血再统一判定死亡，不存在「先被打死就打不出手」。",
        "基础数值 = 双方当前面板攻击力（含已生效的 +X/-X 修正）。",
    ],
    "note": "出现在卡面上即「与一个敌方单位战斗」；它不消耗指挥点、不占用本回合攻击次数，"
            "也不是关键词，卡面上不显示词条徽标。",
}

# ---------------------------------------------------------------- 术语：回合时点
# 卡面上的「回合开始时」与「回合结束时」是两个相邻、且互不重叠的结算窗口：
#   · 回合结束时 = 点击「结束回合」按钮后的一瞬间，交给对手之前（属于刚结束回合的玩家）
#   · 回合开始时 = 回合开始的一瞬间，早于恢复指挥点 / 动员 / 抽牌（属于即将开始回合的玩家）
TURN_TIMING = {
    "name": "回合时点",
    "short": "「回合开始时」/「回合结束时」",
    "desc": "两个相邻的结算窗口，中间没有任何其他动作。谁在回合就是谁的效果触发，"
            "对手的同名效果不会交叉触发。",
    "order": [
        "① 你点击「结束回合」按钮",
        "②【回合结束时】结算「刚刚结束回合的玩家」的全部回合结束效果",
        "③ 该玩家场上单位的压制状态解除（延迟一回合的压制到此为止）",
        "④ 行动权交给对手（此时才轮到对手）",
        "⑤ 回合数 +1；上一回合获得的「直到回合结束」临时关键词失效",
        "⑥【回合开始时】结算「即将开始回合的玩家」的全部回合开始效果",
        "⑦ 恢复指挥点（上限 +1 并补满，最高 12）、反制到期结算",
        "⑧ 单位行动次数刷新，动员单位 +1/+1",
        "⑨ 抽 1 张牌（先手第一回合不抽）",
    ],
    "turn_start": {
        "name": "回合开始时",
        "at": "回合开始的一瞬间",
        "owner": "触发者是「即将开始这个回合的玩家」",
        "points": [
            "是本回合最先发生的事：早于恢复指挥点、早于反制到期、早于动员、早于抽牌。",
            "因此「回合开始时，随机获得 1 点指挥点」这类效果不会被随后的补满冲掉之前的临时指挥点；"
            "而「回合开始时失去一个指挥点槽」会在 ⑦ 正常恢复。",
            "上一回合的「直到回合结束」临时关键词已在 ⑤ 失效，回合开始时拿到的是干净的面板。",
            "对手的回合开始时，你的回合开始效果不会触发。",
        ],
    },
    "turn_end": {
        "name": "回合结束时",
        "at": "点击「结束回合」按钮后的一瞬间，交给对手之前",
        "owner": "触发者是「刚刚结束这个回合的玩家」",
        "points": [
            "晚于你本回合的所有操作（部署 / 攻击 / 指令 / 移动），"
            "早于对手回合的一切动作，包括对手恢复指挥点、动员与抽牌。",
            "因此「回合结束时，抽 1 张牌」抽到的牌不会触发对手的任何回合开始效果。",
            "此时你场上的压制状态尚未解除，解除发生在回合结束效果全部结算完之后。",
            "回合结束效果造成的伤害与死亡照常结算：亡计、被消灭时脚本、胜负判定都会正常触发。",
            "对手的回合结束时，你的回合结束效果不会触发。",
        ],
    },
}

# ---------------------------------------------------------------- 术语：指向
# 卡面效果没写「随机」= 由打出它的人亲手选目标（不是关键词，也不是触发词）。
TARGET_TERM = {
    "name": "指向",
    "short": "没写「随机」＝你自己挑",
    "desc": "效果只要没写「随机」，就是指向：由打出这张牌的人亲手选一个合法目标。",
    "points": [
        "打出手牌后效果不会立刻结算，先在屏幕上方提示「指向一个…」，等你点。",
        "只有符合条件的目标会高亮（如「受伤单位」就只有受伤的亮着），其余半透明、点不动。",
        "场上没有任何符合条件的单位 → 这次效果不触发，相当于没写，无事发生。",
        "写明了「随机」的效果不用选，系统当场随机抽一个。",
        "需要连续选多个目标时会依次提示（「还需 1 个」）。",
        "AI 不弹提示：自动挑当前最能打的目标，保证节奏不中断。",
    ],
    "note": "指向只决定「目标怎么选」，既不是关键词，也不是效果触发词。",
}

INHIBIT_TERM = {
    "name": "抑制",
    "short": "被抑制的单位失去所有关键词和能力，并重置攻击力和防御力",
    "desc": "抑制（KARDS 官方口径）：被抑制的单位失去所有关键词和能力，并重置攻击力和"
            "防御力（攻击力 / 防御上限 / 行动花费回到卡面数值）；被抑制单位返回手中后，"
            "将失去抑制状态。本项目血量细则：已损失的血量不会回复。",
    "points": [
        "攻击力、防御上限、行动花费直接回到卡面数值（增益与减益一并清除）。",
        "血量规则：当前血量高于卡面上限时，扣掉增益带来的血量；不高于卡面上限时保持当前血量（说明增益血量已被伤害消耗）。",
        "例①：2/2 单位剩 2/1，获得 +1/+2 变成 3/3 → 此时抑制，变回 2/1。",
        "例②：上例中抑制前又被打了变成 3/2 → 此时抑制，变回 2/2。",
        "失去所有关键词：含卡面自带的守护 / 烟幕 / 伏击 / 重甲 / 闪击等全部清空，"
        "被授予的词条（含「直到回合结束」的临时词条）一并移除。",
        "效果全部停摆：部署 / 亡计 / 攻击时等触发脚本、光环（既不发出也不接受）、"
        "「未受伤加成」、伤害加成（如「对步兵伤害 +1」「伤害翻倍」）都不再生效。",
        "返回手中后失去抑制状态：重新部署即恢复正常词条与能力（抑制只跟随场上的单位）。",
        "抑制不会消灭单位：血量最低保留 1。单位攻击力没有上限，抑制只是回到卡面数值。",
    ],
    "note": "「抑制」与「压制」是两个不同的术语，切勿混用："
            "① 压制（KARDS 官网 vocabulary）：被压制的单位不能移动或攻击，"
            "直到该单位所有者的下个回合开始时解除（KARDS Wiki 记为「下个回合结束时移除」，"
            "本项目实现为拥有者回合结束时解除，与 Wiki 口径一致）；"
            "② 抑制：被抑制的单位失去所有关键词与能力，数值回卡面，"
            "持续存在，除非该单位返回手中或离开战场。",
}

FRONTLINE_TERM = {
    "name": "前线",
    "short": "双方支援阵线之间的中间阵线，同一时间只能由一方控制",
    "desc": "前线是位于两条支援阵线之间的中间阵线，把战场分成敌我两侧，最多容纳 5 个单位。",
    "points": [
        "同一时间只有一方能控制前线：敌方单位在前线时，必须先消灭他们，才能移动己方单位进入。",
        "前线最多容纳 5 个单位。",
        "前线单位可以攻击敌方支援阵线上的单位和敌方总部；同时会被敌方支援阵线的单位直接攻击。",
        "单位只能从己方支援阵线移动进入前线；进入前线后一般不能退回（撤退类效果除外）。",
        "步兵和坦克必须先进入前线，才能攻击敌方支援阵线上的单位与总部。",
    ],
    "note": "定义参照 KARDS 官方帮助中心《Battlefield elements: The Frontline》"
            "（support.kards.com）。",
}

RETREAT_TERM = {
    "name": "撤退",
    "short": "前线单位退回支援阵线；支援线满或本就在支援线则返回手牌",
    "desc": "撤退（KARDS 官方口径）：前线单位撤退时退回己方支援阵线；"
            "若支援阵线已满，或该单位本就从支援阵线撤退，则返回所有者手牌；"
            "若仍无法返回手牌，该单位被直接移除。",
    "points": [
        "官方：从前线撤退 → 退回支援阵线（不是直接回手）。",
        "官方：支援线已满、或本就在支援线撤退 → 返回手牌。",
        "本项目实现：撤退类效果统一将单位返回其所有者手牌（简化了「退回支援阵线」这一步）。",
    ],
    "note": "定义参照 KARDS 官网 vocabulary 与 KARDS Wiki「撤退」词条。"
            "本项目与官方的差异已在上方「本项目实现」标注。",
}

# 关键词与单位类型的相容性
KW_ALLOWED_TYPES = {
    KW_BLITZ:       UNIT_TYPE_LIST,
    KW_FURY:        UNIT_TYPE_LIST,
    KW_GUARD:       [UNIT_INFANTRY, UNIT_TANK, UNIT_HELICOPTER, UNIT_ARTILLERY],
    KW_SMOKE:       [UNIT_INFANTRY, UNIT_TANK, UNIT_ARTILLERY, UNIT_BOMBER, UNIT_HELICOPTER],
    KW_AMBUSH:      UNIT_TYPE_LIST,
    KW_DESTRUCTION: UNIT_TYPE_LIST,
    KW_ARMOR:       [UNIT_INFANTRY, UNIT_TANK, UNIT_HELICOPTER],
    KW_SHOCK:       [UNIT_INFANTRY, UNIT_TANK, UNIT_HELICOPTER],
    KW_MOBILIZE:    [UNIT_INFANTRY, UNIT_TANK],
    KW_DEPLOY:      UNIT_TYPE_LIST,
    KW_IMMUNE:      UNIT_TYPE_LIST,
}

# ---------------------------------------------------------------- 研发点 / 权重解锁
# 战雷式：每一级需要累积研发点解锁下一权重等级的卡包
RESEARCH_THRESHOLDS = {
    1.0: 0,
    2.0: 600,
    3.0: 2200,
    4.0: 6000,
    5.0: 15000,
}

# 单场对战研发点产出
RP_WIN = 120
RP_LOSS = 45
RP_PER_KILL = 8
RP_PER_HQ_DAMAGE = 2
RP_FIRST_WIN_OF_DAY = 200

# 货币
CURRENCY_NAME = "万无黑币"   # 通用货币单位

# 卡包
PACK_SIZE = 5
PACK_PRICE = 100          # 通用卡包：100 万无黑币
PACK_NATION_PRICE = 150   # 指定国家卡包：150 万无黑币

# 单场对战货币产出
COIN_WIN = 90
COIN_LOSS = 35

# 收藏分解（超出可携带上限的副本自动转为军械资源）
SCRAP_VALUE = {"elite": 400, "special": 160, "limited": 60, "standard": 20}
CRAFT_COST = {"elite": 1600, "special": 640, "limited": 240, "standard": 80}
