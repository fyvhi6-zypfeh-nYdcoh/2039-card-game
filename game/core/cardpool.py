# -*- coding: utf-8 -*-
"""
2039 v2 卡池生成器
=============================
按 国家 × 权重 × 稀有度 生成全部卡牌。
  主国 50 张 / 盟国 25 张（副国已整体移除）
  另为每个主国生成 1 张总部卡。

数据结构（dict，可直接 JSON 序列化）：
{
  "id","name","country","country_name","tier","weight","rarity","kind",
  "unit_type","cost","op_cost","atk","hp","keywords","params","text",
  "order_effect","cm_trigger","effects"(效果脚本：deploy/death/draw)
}
"""

import json
import os
import random

from . import rules as R
from . import countries as C
from . import effects as E
from . import vanilla as V
from . import cardclass as CC

# 国家代码 -> 国家简称（卡名前缀统一用它）
NATION_SHORT = {n["code"]: n["short"] for n in C.ALL_NATIONS}

# ------------------------------------------------------------------ 命名素材
UNIT_NOUNS = {
    R.UNIT_INFANTRY: ["步兵师", "摩托化步兵旅", "空降兵团", "山地步兵营", "民兵纵队",
                      "突击队", "近卫步兵团", "伞兵营", "边防步兵团", "机械化步兵连",
                      "掷弹兵营", "轻装步兵队"],
    R.UNIT_TANK:     ["装甲旅", "坦克营", "机械化师", "重装甲团", "突击炮旅",
                      "轻型坦克连", "近卫坦克军", "装甲侦察营", "中型坦克团"],
    R.UNIT_ARTILLERY: ["火炮阵地", "自行火炮营", "火箭炮旅", "榴弹炮团", "岸防炮台",
                       "重炮群", "加农炮营", "迫击炮连", "列车炮组"],
    R.UNIT_FIGHTER:  ["战斗机中队", "截击机联队", "制空航空团", "全天候战斗机队",
                      "护航战斗机大队", "夜间战斗机队"],
    R.UNIT_BOMBER:   ["轰炸机联队", "俯冲轰炸机中队", "战略轰炸机队", "鱼雷轰炸机队",
                      "夜间轰炸机大队", "重型轰炸机团"],
    R.UNIT_HELICOPTER: ["武装直升机大队", "突击直升机中队", "侦察直升机队",
                        "运输直升机群", "反坦克直升机分队", "搜救直升机队"],
}

ELITE_TITLES = ["王牌", "铁血", "赤色黎明", "雷霆", "不朽", "终末", "破晓"]
SPECIAL_TITLES = ["精锐", "近卫", "铁壁", "疾风", "烈焰", "夜枭"]

ORDER_NOUNS = ["焦土令", "总动员", "空袭警报", "后勤补给", "炮火准备", "闪电推进",
               "无线电静默", "战略撤退", "情报破译", "紧急维修", "钢铁洪流", "夜袭",
               "围歼作战", "增援请求", "弹幕覆盖", "全面反击", "血色黎明", "铁壁防线",
               "破袭战", "纵深突击", "火力压制", "兵站前移"]

COUNTER_NOUNS = ["雷达警戒", "伏击部署", "应急机动", "反制炮击", "空中巡逻",
                 "伪装阵地", "反间谍网", "预备队", "防空哨戒"]

# 指令效果表与反制触发表已迁移到 cardclass.py（分类总表），此处不再重复定义。

# 费用表 / 稀有度加成 / 种类配比 全部来自 cardclass.py（分类总表）
COST_TABLE = {w: t["cost"] for w, t in CC.WEIGHT_TIER.items()}
TIER_STAT_BONUS = CC.TIER_STAT_BONUS
KIND_UNIT_P = CC.KIND_UNIT_P


# ------------------------------------------------------------------ 手工指定卡
# 由设计者逐张敲定的卡牌，覆盖生成器产出的同名槽位。
# 数值格式沿用 KARDS 玩家黑话：部署费 / 行动费 / 攻 / 防（「5k1」= 5 费行动 1）
# 目前用于白迁（＝德国）的全部 5 张精英卡。
MANUAL_ELITE_BAQIAN = [
    {
        # 5k1 步兵 闪击 5/5
        "name": "莫斯克第198师", "unit_type": R.UNIT_INFANTRY,
        "cost": 5, "op_cost": 1, "atk": 5, "hp": 5,
        "keywords": [R.KW_BLITZ], "params": {},
        "aura": {"scope": "allies", "damage_bonus": 3,
                 "filter": {"field": "atk", "op": ">=", "value": 4}},
        "effects": [],
        "note": "友方攻击力不小于 4 的单位造成的伤害 +3（含自身，目标含总部）",
    },
    {
        # 10k3 炮兵 6/4  部署：敌方所有单位返回手牌
        "name": "AH10", "unit_type": R.UNIT_ARTILLERY,
        "cost": 10, "op_cost": 3, "atk": 6, "hp": 4,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "return_hand", "target": {"of": "enemies", "pick": "all"}}]}],
        "note": "部署：使敌方所有单位返回其所有者手牌",
    },
    {
        # 5k2 战斗机 闪击 4/5  击杀后 +2/+2
        "name": "V-1 密史脱拉", "unit_type": R.UNIT_FIGHTER,
        "cost": 5, "op_cost": 2, "atk": 4, "hp": 5,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [{"trigger": "attack_kill", "steps": [
            {"op": "buff", "target": {"of": "self"}, "atk": 2, "hp": 2}]}],
        "note": "本单位攻击时，若将其消灭，获得 +2/+2",
    },
    {
        # 7k3 坦克 闪击 重甲1 5/5  部署：消灭其他所有坦克和步兵
        "name": "勒克莱尔v2", "unit_type": R.UNIT_TANK,
        "cost": 7, "op_cost": 3, "atk": 5, "hp": 5,
        "keywords": [R.KW_BLITZ, R.KW_ARMOR], "params": {R.KW_ARMOR: 1}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "destroy", "target": {
                "of": "any", "pick": "all", "exclude_source": True,
                "filter": {"field": "unit_type", "op": "in",
                           "value": [R.UNIT_INFANTRY, R.UNIT_TANK]}}}]}],
        "note": "部署：消灭其他所有坦克和步兵",
    },
    {
        # 4k1 步兵 3/3  光环：友方坦克与战斗机获得闪击和 +1 攻击力
        "name": "大高加索第218师", "unit_type": R.UNIT_INFANTRY,
        "cost": 4, "op_cost": 1, "atk": 3, "hp": 3,
        "keywords": [], "params": {},
        "aura": {"scope": "allies", "atk": 1, "keywords": [R.KW_BLITZ],
                 "filter": {"field": "unit_type", "op": "in",
                            "value": [R.UNIT_TANK, R.UNIT_FIGHTER]}},
        "effects": [],
        "note": "友方坦克和战斗机具有闪击和 +1 攻击力",
    },
]

# 无黑（＝美国）的 5 张精英卡，同样由设计者逐张敲定。
MANUAL_ELITE_WUHEI = [
    {
        # 7k2 步兵 闪击 5/6  攻击时：使友方卡组顶单位获得 +2/+1
        "name": "海啸师", "unit_type": R.UNIT_INFANTRY,
        "cost": 7, "op_cost": 2, "atk": 5, "hp": 6,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [{"trigger": "attack", "steps": [
            {"op": "buff_deck", "side": "self", "atk": 2, "hp": 1}]}],
        "note": "本单位攻击时，使友方卡组顶单位获得 +2/+1",
    },
    {
        # 8k2 坦克 闪击 重甲1 6/6  友方回合开始时获得冲击
        "name": "M2A1艾布拉姆斯", "unit_type": R.UNIT_TANK,
        "cost": 8, "op_cost": 2, "atk": 6, "hp": 6,
        "keywords": [R.KW_BLITZ, R.KW_ARMOR], "params": {R.KW_ARMOR: 1}, "aura": None,
        "effects": [{"trigger": "turn_start", "steps": [
            {"op": "add_keyword", "keyword": R.KW_SHOCK, "target": "self"}]}],
        "note": "友方回合开始时，本单位获得冲击（下次攻击不受反击且无视伏击）",
    },
    {
        # 6k 指令：对敌方支援阵线所有目标造成 3 点伤害，敌方失去一个指挥点槽
        "name": "战略轰炸", "kind": R.KIND_ORDER,
        "cost": 6,
        "order_steps": [
            {"op": "damage", "value": 3,
             "target": {"of": "enemies", "pick": "all", "line": "enemy_support"}},
            {"op": "destroy_slot", "n": 1, "side": "enemy"},
        ],
        "note": "对敌方支援阵线所有目标造成 3 点伤害；敌方失去一个指挥点槽",
    },
    {
        # 4k1 步兵 2/3  友方额外获得指挥点槽时，随机一个友方单位 +2/+2
        "name": "第3海军陆战队", "unit_type": R.UNIT_INFANTRY,
        "cost": 4, "op_cost": 1, "atk": 2, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "slot_gain", "steps": [
            {"op": "buff", "target": {"of": "allies", "pick": "random"},
             "atk": 2, "hp": 2}]}],
        "note": "友方额外获得指挥点槽时，随机使一个友方单位获得 +2/+2",
    },
    {
        # 10k3 坦克 闪击 重甲2 8/8  本单位在前线时，友方总部防御力无法降至 1 以下
        "name": "M2A2-1枪骑兵", "unit_type": R.UNIT_TANK,
        "cost": 10, "op_cost": 3, "atk": 8, "hp": 8,
        "keywords": [R.KW_BLITZ, R.KW_ARMOR], "params": {R.KW_ARMOR: 2},
        "aura": {"scope": "allies", "hq_floor": 1,
                 "hq_floor_when": {"line": "front"}},
        "effects": [],
        "note": "本单位在前线时，友方总部防御力无法降至 1 以下",
    },
]

# 大累共和国（＝日本玩法：狂热冲锋 / 亡计 / 以指挥点槽换收益）的 5 张精英卡。
# 主国精英槽位每权重 1 个共 5 个，这 5 张正好占满大累的全部精英槽位。
MANUAL_ELITE_DALEI = [
    {
        # 9k3 坦克 重甲2 9/8  攻击时获得 -1 重甲；部署：抑制所有具有守护的单位
        "name": "豹2A5", "unit_type": R.UNIT_TANK,
        "cost": 9, "op_cost": 3, "atk": 9, "hp": 8,
        "keywords": [R.KW_ARMOR], "params": {R.KW_ARMOR: 2}, "aura": None,
        "effects": [
            {"trigger": "attack", "steps": [
                {"op": "armor_mod", "value": -1, "target": "self"}]},
            {"trigger": "deploy", "steps": [
                {"op": "inhibit", "target": {"of": "any", "pick": "all",
                                             "keyword": R.KW_GUARD}}]},
        ],
        "fx_text": "攻击时：本单位获得 -1 重甲。部署：抑制所有具有守护的单位。",
        "note": "重甲2；攻击时获得 -1 重甲；部署：抑制所有具有守护的单位",
    },
    {
        # 2k 指令：对所有敌方单位造成 2 点伤害，友方失去一个指挥点槽
        "name": "雷霆破晓", "kind": R.KIND_ORDER, "cost": 2,
        "order_steps": [
            {"op": "damage", "value": 2,
             "target": {"of": "enemies", "pick": "all"}},
            {"op": "destroy_slot", "side": "self", "n": 1},
        ],
        "fx_text": "对所有敌方单位造成 2 点伤害。友方失去一个指挥点槽。",
        "note": "对所有敌方单位造成 2 点伤害，友方失去一个指挥点槽",
    },
    {
        # 2k 指令：使友方所有单位获得免疫和闪击，直到回合结束
        "name": "闪电征服", "kind": R.KIND_ORDER, "cost": 2,
        "order_steps": [
            {"op": "add_keyword", "keyword": R.KW_IMMUNE, "until": "end_of_turn",
             "target": {"of": "allies", "pick": "all"}},
            {"op": "add_keyword", "keyword": R.KW_BLITZ, "until": "end_of_turn",
             "target": {"of": "allies", "pick": "all"}},
        ],
        "fx_text": "使友方所有单位获得「免疫」和「闪击」，直到回合结束。",
        "note": "使友方所有单位获得免疫和闪击，直到回合结束",
    },
    {
        # 3k1 战斗机 1/3  部署：抽 2 张花费为 1 的单位
        "name": "D287", "unit_type": R.UNIT_FIGHTER,
        "cost": 3, "op_cost": 1, "atk": 1, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "draw", "n": 2, "of_kind": "unit",
             "filter": {"field": "cost", "op": "==", "value": 1}}]}],
        "fx_text": "部署：抽 2 张花费为 1 的单位。",
        "note": "部署：抽 2 张花费为 1 的单位",
    },
    {
        # 4k2 战斗机 伏击 3/4  若未受伤，具有 +2 攻击力和奋战
        "name": "F-35-D-2040", "unit_type": R.UNIT_FIGHTER,
        "cost": 4, "op_cost": 2, "atk": 3, "hp": 4,
        "keywords": [R.KW_AMBUSH], "params": {}, "aura": None,
        "if_undamaged": {"atk": 2, "keywords": [R.KW_FURY]},
        "effects": [],
        "note": "伏击；若本单位未受伤，具有 +2 攻击力和奋战",
    },
]

# 伊希维亚（＝英国）的 5 张金卡（精英稀有度），由设计者逐张敲定（2026-11-01）。
MANUAL_ELITE_YIXIWEI = [
    {
        # 4k 指令：将 2 张伊希维亚轻型战斗机加入支援阵线，使其获得闪击
        "name": "HMS 伊希海峡号", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "summon", "n": 2, "country": "yixiwei",
             "unit_types": [R.UNIT_FIGHTER], "weight_classes": ["light"],
             "line": "support", "keywords": [R.KW_BLITZ]},
        ],
        "fx_text": "将 2 张伊希维亚轻型战斗机加入支援阵线，使其获得「闪击」。",
        "note": "将 2 张伊希维亚轻型战斗机加入支援阵线，使其获得闪击",
    },
    {
        # 3k 反制：敌方使用指令时，将其反制。抽一张牌
        "name": "AUTRA", "kind": R.KIND_COUNTER, "cost": 3,
        "cm_trigger": {"key": "enemy_order", "param": 0},
        "fx_text": "反制：敌方使用指令时，抵消该指令，并抽 1 张牌。",
        "note": "敌方使用指令时，将其反制。抽一张牌",
    },
    {
        # 3k1 步兵 3/5  部署：使一个前线单位撤退，然后若前线没有单位，获得闪击
        "name": "第一空降旅", "unit_type": R.UNIT_INFANTRY,
        "cost": 3, "op_cost": 1, "atk": 3, "hp": 5,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "return_hand",
             "target": {"of": "any", "line": "front", "pick": "random"}},
            {"op": "if",
             "cond": {"unit_count": True, "line": "front", "owner": "any",
                      "op": "==", "value": 0},
             "then": [{"op": "add_keyword", "keyword": R.KW_BLITZ,
                       "target": "self"}]},
        ]}],
        "fx_text": "部署：使一个前线单位撤退，然后若前线没有单位，获得「闪击」。",
        "note": "部署：使一个前线单位撤退，然后若前线没有单位，获得闪击",
    },
    {
        # 4k2 战斗机 闪击 4/4  友方非伊希维亚卡获得 +2 花费；
        # 本单位被敌方指令指向或攻击时，抽一张牌
        "name": "台风4000-AH", "unit_type": R.UNIT_FIGHTER,
        "cost": 4, "op_cost": 2, "atk": 4, "hp": 4,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "hand_cost_aura": {"cost": 2, "exclude_own_country": True},
        "effects": [
            {"trigger": "targeted_by_order",
             "steps": [{"op": "draw", "n": 1, "side": "self"}]},
            {"trigger": "attacked",
             "steps": [{"op": "draw", "n": 1, "side": "self"}]},
        ],
        "fx_text": "本单位被敌方指令指向或攻击时，抽一张牌。",
        "note": "闪击；友方非伊希维亚卡获得 +2 花费；本单位被敌方指令指向或攻击时，抽一张牌",
    },
    {
        # 4k 指令：使友方总部获得 +6 防御力，抽 2 张牌
        "name": "前线慰问", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "buff_hq", "hp": 6, "side": "self"},
            {"op": "draw", "n": 2, "side": "self"},
        ],
        "fx_text": "使友方总部获得 +6 防御力。抽 2 张牌。",
        "note": "使友方总部获得 +6 防御力，抽 2 张牌",
    },
]

# 伊希维亚（＝英国）的 10 张手工银卡（2026-12-12 敲定），恰好占满 special 档槽位。
MANUAL_SPECIAL_YIXIWEI = [
    {
        # 3k3 步兵 烟幕 0/4  友方伊希维亚五代机花费 -3
        "name": "皇家空军地勤", "unit_type": R.UNIT_INFANTRY,
        "cost": 3, "op_cost": 3, "atk": 0, "hp": 4,
        "keywords": [R.KW_SMOKE], "params": {}, "aura": None,
        "hand_cost_aura": {"cost": -3, "only_country": "yixiwei",
                           "only_tags": ["gen5"]},
        "effects": [],
        "fx_text": "友方伊希维亚五代机获得 -3 花费。",
        "note": "友方伊希维亚五代机获得 -3 花费",
    },
    {
        # 3k2 战斗机 2/3  部署：开发一张伊希维亚五代机，使其获得 +2/+3
        "name": "CL台风90", "unit_type": R.UNIT_FIGHTER,
        "cost": 3, "op_cost": 2, "atk": 2, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "develop", "country": "yixiwei", "tags": ["gen5"]},
            {"op": "buff_hand", "of": "developed", "atk": 2, "hp": 3}]}],
        "fx_text": "部署：开发一张伊希维亚五代机，使其获得 +2/+3。",
        "note": "部署：开发一张伊希维亚五代机并使其获得 +2/+3",
    },
    {
        # 3k 指令：本回合友方空军行动花费为 0
        "name": "最光辉的时刻", "kind": R.KIND_ORDER, "cost": 3,
        "order_steps": [{"op": "op_cost_zero_this_turn", "category": "air"}],
        "fx_text": "本回合，友方空军的行动花费为 0。",
        "note": "本回合友方空军行动花费为 0",
    },
    {
        # 4k 指令：抽一张单位，抽一张指令
        "name": "第二次机会", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "draw", "n": 1, "of_kind": "unit"},
            {"op": "draw", "n": 1, "of_kind": "order"}],
        "fx_text": "抽一张单位牌。抽一张指令牌。",
        "note": "抽一张单位与一张指令",
    },
    {
        # 4k2 直升机 3/3  部署：召集多伦飞鱼KL3，并使其获得闪击和 +2/+2
        "name": "黑鹰-42", "unit_type": R.UNIT_HELICOPTER,
        "cost": 4, "op_cost": 2, "atk": 3, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "summon", "card": "多伦飞鱼KL3"},
            {"op": "buff", "target": {"of": "summoned"}, "atk": 2, "hp": 2},
            {"op": "add_keyword", "target": {"of": "summoned"},
             "keyword": R.KW_BLITZ}]}],
        "fx_text": "部署：召集一张多伦飞鱼KL3，使其获得闪击和 +2/+2。",
        "note": "部署：召集多伦飞鱼KL3 并使其获得闪击与 +2/+2",
    },
    {
        # 5k2 战斗机 2/3  回合开始 +2/+2、抽 1、总部 +1 防，三次后自毁
        "name": "SPC·飞鸟", "unit_type": R.UNIT_FIGHTER,
        "cost": 5, "op_cost": 2, "atk": 2, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "turn_start", "steps": [
            {"op": "buff", "target": "self", "atk": 2, "hp": 2},
            {"op": "draw", "n": 1, "side": "self"},
            {"op": "buff_hq", "hp": 1, "side": "self"},
            {"op": "count_then", "key": "spc_bird", "n": 3,
             "steps": [{"op": "destroy_self"}]}]}],
        "fx_text": "友方回合开始时：获得 +2/+2，抽一张牌，友方总部 +1 防御力。三次后消灭本单位。",
        "note": "友方回合开始 +2/+2、抽 1、总部 +1 防，三次后自毁",
    },
    {
        # 6k3 轰炸机 3/3  部署：抽一张单位，战斗机则 +2/+2，否则再抽一张
        "name": "卡兰巴托", "unit_type": R.UNIT_BOMBER,
        "cost": 6, "op_cost": 3, "atk": 3, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "draw", "n": 1, "of_kind": "unit"},
            {"op": "if", "cond": {"drawn_card_field": "unit_type",
                                 "value": R.UNIT_FIGHTER},
             "then": [{"op": "buff", "target": "self", "atk": 2, "hp": 2}],
             "else": [{"op": "draw", "n": 1, "side": "self"}]}]}],
        "fx_text": "部署：抽一张单位牌。若抽到战斗机，使本单位获得 +2/+2，否则再抽一张牌。",
        "note": "部署抽单位；战斗机则 +2/+2，否则再抽一张",
    },
    {
        # 6k2 步兵 伏击 守护 5/5  部署：抉择复制一张手牌或单位到卡组顶
        "name": "舍伍德高地人团", "unit_type": R.UNIT_INFANTRY,
        "cost": 6, "op_cost": 2, "atk": 5, "hp": 5,
        "keywords": [R.KW_AMBUSH, R.KW_GUARD], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "copy_chosen_to_deck", "target": {"of": "choice_hand_or_unit",
                                                     "pick": "choose"}}]}],
        "fx_text": "部署：抉择——将一张手牌或场上单位的复制加入你的卡组顶。",
        "note": "部署：玩家点选手牌或单位，复制加入卡组顶",
    },
    {
        # 3k1 战斗机 1/3  部署：友方单位 +1 防且攻击力等于防御力
        "name": "RFA台风", "unit_type": R.UNIT_FIGHTER,
        "cost": 3, "op_cost": 1, "atk": 1, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "buff", "target": {"of": "allies", "pick": "choose"},
             "atk": 0, "hp": 1},
            {"op": "set_atk_to_hp", "target": {"of": "last_targets"}}]}],
        "fx_text": "部署：使一个友方单位获得 +1 防御力，并使其攻击力等于其防御力。",
        "note": "部署：友方单位 +1 防且攻击力等于防御力",
    },
    {
        # 5k2 战斗机 4/4  部署：前线单位撤退且行动花费 +5
        "name": "电子实验战斗机", "unit_type": R.UNIT_FIGHTER,
        "cost": 5, "op_cost": 2, "atk": 4, "hp": 4,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "return_hand", "target": {"of": "any", "pick": "choose",
                                             "line": "front"}},
            {"op": "hand_op_cost", "value": 6}]}],
        "fx_text": "部署：使一个前线单位撤退，其行动花费变为 5。",
        "note": "部署：前线单位撤退且行动花费 +5",
    },
]

# 拿加（＝苏联风：人海步兵 / 重甲 / 大纵深炮兵）的 5 张精英卡（2026-11-08 敲定）。
MANUAL_ELITE_NAJIA = [
    {
        # 3k2 战斗机 2/3  友方单位部署或加入时，使其获得 +1/+1 和闪击
        "name": "Su-58", "unit_type": R.UNIT_FIGHTER,
        "cost": 3, "op_cost": 2, "atk": 2, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [
            {"trigger": "ally_deploy", "steps": [
                {"op": "buff", "target": {"of": "deployed"}, "atk": 1, "hp": 1},
                {"op": "add_keyword", "keyword": R.KW_BLITZ,
                 "target": {"of": "deployed"}},
            ]},
            {"trigger": "ally_add", "steps": [
                {"op": "buff", "target": {"of": "deployed"}, "atk": 1, "hp": 1},
                {"op": "add_keyword", "keyword": R.KW_BLITZ,
                 "target": {"of": "deployed"}},
            ]},
        ],
        "fx_text": "友方单位部署或加入阵线时，使其获得 +1/+1 与「闪击」。",
        "note": "友方单位部署或加入时，使其获得 +1/+1 和闪击",
    },
    {
        # 5k1 步兵 4/4  部署：消灭一个受伤单位
        "name": "晨港4师", "unit_type": R.UNIT_INFANTRY,
        "cost": 5, "op_cost": 1, "atk": 4, "hp": 4,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "destroy",
             "target": {"of": "any", "pick": "random", "damaged": True}}]}],
        "fx_text": "部署：消灭一个受伤单位。",
        "note": "部署：消灭一个受伤单位",
    },
    {
        # 7k 指令：抉择 —— 消灭所有陆军 / 消灭所有空军（全场无差别，含友方）
        "name": "战略重心", "kind": R.KIND_ORDER, "cost": 7,
        "choices": [
            {"label": "消灭所有陆军",
             "steps": [{"op": "destroy",
                        "target": {"of": "any", "pick": "all",
                                   "category": "land"}}]},
            {"label": "消灭所有空军",
             "steps": [{"op": "destroy",
                        "target": {"of": "any", "pick": "all",
                                   "category": "air"}}]},
        ],
        "fx_text": "抉择：消灭所有陆军，或消灭所有空军。",
        "note": "抉择：消灭所有陆军或消灭所有空军",
    },
    {
        # 9k2 步兵 9/9 闪击 守护  若在手中，敌方抽牌时获得 -1 花费
        "name": "近卫步兵第1旅", "unit_type": R.UNIT_INFANTRY,
        "cost": 9, "op_cost": 2, "atk": 9, "hp": 9,
        "keywords": [R.KW_BLITZ, R.KW_GUARD], "params": {}, "aura": None,
        "effects": [{"trigger": "enemy_draw", "steps": [
            {"op": "cost_down", "n": 1}]}],
        "fx_text": "若本单位在你的手中，敌方每次抽牌时，本单位获得 -1 花费。",
        "note": "若在手中，敌方抽牌时，获得-1花费",
    },
    {
        # 4k2 战斗机 4/4 闪击  部署：随机消灭一个其他友方单位；亡计：抽一张牌
        "name": "Su-30", "unit_type": R.UNIT_FIGHTER,
        "cost": 4, "op_cost": 2, "atk": 4, "hp": 4,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [
            {"trigger": "deploy", "steps": [
                {"op": "destroy", "target": {"of": "allies", "pick": "random",
                                             "exclude_source": True}}]},
            {"trigger": "death", "steps": [{"op": "draw", "n": 1, "side": "self"}]},
        ],
        "fx_text": "部署：随机消灭一个其他友方单位。亡计：抽 1 张牌。",
        "note": "部署：随机消灭一个友方单位。亡计：抽一张牌",
    },
]

# 末国的 5 张金卡（精英稀有度），由设计者逐张敲定。
MANUAL_ELITE_MOGUO = [
    {
        # 4k1 步兵 3/3 守护  部署：消灭一个攻击力不小于 5 的单位
        "name": "影73团", "unit_type": R.UNIT_INFANTRY,
        "cost": 4, "op_cost": 1, "atk": 3, "hp": 3,
        "keywords": [R.KW_GUARD], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "destroy",
             "target": {"of": "any", "pick": "random",
                        "filter": {"field": "atk", "op": ">=", "value": 5}}}]}],
        "fx_text": "部署：消灭一个攻击力不小于 5 的单位。",
        "note": "部署：消灭一个攻击力不小于5的单位",
    },
    {
        # 5k2 坦克 4/4  部署：使一个敌方单位变为 1/1，并使其获得 +3 行动花费
        "name": "EZI76-A", "unit_type": R.UNIT_TANK,
        "cost": 5, "op_cost": 2, "atk": 4, "hp": 4,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "set_stats", "target": {"of": "enemies", "pick": "random"},
             "atk": 1, "hp": 1, "op_cost_delta": 3}]}],
        "fx_text": "部署：使一个敌方单位变为 1/1，并使其获得 +3 行动花费。",
        "note": "部署：使一个敌方单位变为1/1，并使其获得+3行动花费",
    },
    {
        # 3k2 战斗机 3/3 闪击  亡计：召集一张「UM-海湾」
        "name": "UM-海湾", "unit_type": R.UNIT_FIGHTER,
        "cost": 3, "op_cost": 2, "atk": 3, "hp": 3,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [{"trigger": "death", "steps": [
            {"op": "summon", "card": "UM-海湾", "n": 1}]}],
        "fx_text": "亡计：召集一张「UM-海湾」（直接加入我方支援阵线）。",
        "note": "亡计：召集一张UM-海湾（召集＝加入支援阵线）",
    },
    {
        # 4k2 武装直升机 3/2  对步兵造成的伤害 +1
        # 部署：压制所有敌方陆军，本单位获得 +2/+1
        "name": "MA20369", "unit_type": R.UNIT_HELICOPTER,
        "cost": 4, "op_cost": 2, "atk": 3, "hp": 2,
        "keywords": [], "params": {}, "aura": None,
        "vs_type_bonus": {"unit_types": [R.UNIT_INFANTRY], "bonus": 1},
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "suppress",
             "target": {"of": "enemies", "pick": "all", "category": "land"}},
            {"op": "buff", "target": "self", "atk": 2, "hp": 1},
        ]}],
        "fx_text": "部署：压制所有敌方陆军，本单位获得 +2/+1。",
        "note": "对步兵造成的伤害+1。部署：压制所有敌方陆军，本单位获得+2+1",
    },
    {
        # 6k 指令  抑制所有敌方单位；伤害随机分配
        "name": "扰乱", "kind": R.KIND_ORDER, "cost": 6,
        "order_steps": [
            {"op": "inhibit", "target": {"of": "enemies", "pick": "all"}},
            {"op": "damage_split", "value_from": "sum_ally_atk",
             "include_hq": True},
        ],
        "fx_text": "抑制所有敌方单位。造成等同于友方单位攻击力总和的伤害，"
                   "随机分配至所有敌方目标（每 1 点伤害独立随机选择目标，含敌方总部）。",
        "note": "抑制所有敌方单位。造成等同于友方单位攻击力总和的伤害随机分配至所有敌方目标",
    },
]

# 无黑（＝美国）的 10 张银卡（特殊稀有度），由设计者逐张敲定。
# 前 3 张为早期定稿，后 7 张为 2026-10-29 追加，合计正好占满无黑的全部银卡槽位。
MANUAL_SPECIAL_WUHEI = [
    {
        # 1k 指令：使一个单位获得 +1/+1，抽一张牌
        "name": "为了自由", "kind": R.KIND_ORDER, "cost": 1,
        "order_steps": [
            {"op": "buff", "target": {"of": "allies", "pick": "random"}, "atk": 1, "hp": 1},
            {"op": "draw", "n": 1, "side": "self"},
        ],
        "note": "使一个友方单位获得 +1/+1；抽一张牌",
        "fx_text": "使一个友方单位获得 +1/+1。抽一张牌。",
    },
    {
        # 3k2 步兵 2/3  友方额外获得指挥点槽时，抽一张牌
        "name": "第2军需连", "unit_type": R.UNIT_INFANTRY,
        "cost": 3, "op_cost": 2, "atk": 2, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "slot_gain", "steps": [
            {"op": "draw", "n": 1, "side": "self"}]}],
        "note": "友方额外获得指挥点槽时，抽一张牌",
        "fx_text": "友方额外获得指挥点槽时，抽一张牌。",
    },
    {
        # 1k1 步兵 烟幕 1/2  友方单位移至前线时，使其获得 +1 攻击力
        "name": "第221工兵连", "unit_type": R.UNIT_INFANTRY,
        "cost": 1, "op_cost": 1, "atk": 1, "hp": 2,
        "keywords": [R.KW_SMOKE], "params": {}, "aura": None,
        "effects": [{"trigger": "move_front", "steps": [
            {"op": "buff", "target": "moved", "atk": 1, "hp": 0}]}],
        "note": "友方单位移至前线时，使其获得 +1 攻击力",
        "fx_text": "友方单位移至前线时，使其获得 +1 攻击力。",
    },
    {
        # 7k2 战斗机 5/5  部署：与一个单位战斗，若将其消灭，完全修复本单位
        "name": "F-35-2036", "unit_type": R.UNIT_FIGHTER,
        "cost": 7, "op_cost": 2, "atk": 5, "hp": 5,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "fight", "target": {"of": "enemies", "pick": "random"},
             "on_kill": [{"op": "full_heal", "target": "self"}]}]}],
        "note": "部署：与一个单位战斗，若将其消灭，完全修复本单位",
        "fx_text": "部署：与一个单位战斗，若将其消灭，完全修复本单位。",
    },
    {
        # 4k 指令：随机消灭一个前线单位，抑制其相邻单位
        "name": "逐楼抵抗", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "destroy",
             "target": {"of": "any", "line": "front", "pick": "random"}},
            {"op": "suppress", "target": {"of": "adjacent_last_destroyed"}},
        ],
        "note": "随机消灭一个前线单位，压制其相邻单位",
        "fx_text": "随机消灭一个前线单位，压制其相邻单位。",
    },
    {
        # 1k1 步兵 1/2  友方行动花费不小于 3 的单位部署时，友方总部 +1 防御力
        "name": "第20工兵团", "unit_type": R.UNIT_INFANTRY,
        "cost": 1, "op_cost": 1, "atk": 1, "hp": 2,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "ally_deploy", "steps": [
            {"op": "if",
             "cond": {"scope": "deployed", "field": "op_cost", "op": ">=", "value": 3},
             "then": [{"op": "buff_hq", "hp": 1, "side": "self"}]}]}],
        "note": "友方行动花费不小于 3 的单位部署时，使友方总部获得 +1 防御力",
        "fx_text": "友方行动花费不小于 3 的单位部署时，使友方总部获得 +1 防御力。",
    },
    {
        # 6k1 火炮 烟幕 3/3  本单位攻击时无视重甲；对抗空军时 +2 攻击力
        "name": "LAV-V2038型防空炮", "unit_type": R.UNIT_ARTILLERY,
        "cost": 6, "op_cost": 1, "atk": 3, "hp": 3,
        "keywords": [R.KW_SMOKE], "params": {}, "aura": None,
        "pierce_armor": True, "vs_air_atk": 2,
        "effects": [],
        "note": "本单位攻击时无视重甲；对抗空军时具有 +2 攻击力",
        "fx_text": "本单位攻击时无视重甲。对抗空军时具有 +2 攻击力。",
    },
    {
        # 3k3 轰炸机 3/3  一回合一次，本单位消灭敌方单位时，本单位 -1 行动花费
        "name": "B-A03", "unit_type": R.UNIT_BOMBER,
        "cost": 3, "op_cost": 3, "atk": 3, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "attack_kill", "once_per_turn": True, "steps": [
            {"op": "op_cost", "delta": -1, "target": "self"}]}],
        "note": "一回合一次，本单位消灭敌方单位时，本单位降低 1 点行动花费",
        "fx_text": "一回合一次，本单位消灭敌方单位时，本单位降低 1 点行动花费。",
    },
    {
        # 6k3 轰炸机 闪击 7/7  消灭敌方单位时，将其复制加入敌方卡组顶；
        #                      部署：本单位本回合无法攻击敌方总部
        "name": "B2-ME", "unit_type": R.UNIT_BOMBER,
        "cost": 6, "op_cost": 3, "atk": 7, "hp": 7,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [
            {"trigger": "attack_kill", "steps": [
                {"op": "copy_to_deck", "of": "killed", "side": "enemy"}]},
            {"trigger": "deploy", "steps": [{"op": "no_hq_attack"}]},
        ],
        "note": "本单位消灭敌方单位时，将其复制加入敌方卡组顶；部署：本单位本回合无法攻击敌方总部",
        "fx_text": "本单位消灭敌方单位时，将其复制加入敌方卡组顶。部署：本单位本回合无法攻击敌方总部。",
    },
    {
        # 3k 指令：友方支援阵线所有单位 +3 防御力；若剩余指挥点 ≥3，友方全体 -1 行动花费
        "name": "维护线", "kind": R.KIND_ORDER, "cost": 3,
        "order_steps": [
            {"op": "buff", "hp": 3,
             "target": {"of": "allies", "line": "support", "pick": "all"}},
            {"op": "if", "cond": {"player_field": "kredits", "op": ">=", "value": 3},
             "then": [{"op": "op_cost", "delta": -1,
                       "target": {"of": "allies", "pick": "all"}}]},
        ],
        "note": "使友方支援阵线所有单位获得 +3 防御力；若剩余指挥点数不小于 3，"
                "再使友方所有单位降低 1 点行动花费",
        "fx_text": "使友方支援阵线所有单位获得 +3 防御力；若你的剩余指挥点数不小于 3，"
                   "再使友方所有单位降低 1 点行动花费。",
    },
]

# 白迁（＝德国）的 5 张银卡（特殊稀有度），同样由设计者逐张敲定。
MANUAL_SPECIAL_BAQIAN = [
    {
        # 5k2 战斗机 4/5  对总部和陆军造成的伤害翻倍；部署：与一个敌方单位战斗
        "name": "V-3阵风战斗机", "unit_type": R.UNIT_FIGHTER,
        "cost": 5, "op_cost": 2, "atk": 4, "hp": 5,
        "keywords": [], "params": {}, "aura": None,
        "damage_mul": {"mul": 2, "vs": ["hq", "ground"]},
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "fight", "target": {"of": "enemies", "pick": "random"}}]}],
        "note": "对总部和陆军造成的伤害翻倍；部署：与一个敌方单位战斗",
        "fx_text": "部署：与一个敌方单位战斗。",
    },
    {
        # 4k 指令：抽数张牌，直到手牌数与敌方相等
        "name": "第3所", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [{"op": "draw_until", "compare": "enemy_hand"}],
        "note": "抽数张牌，直到手牌数与敌方相等",
        "fx_text": "抽数张牌，直到你的手牌数与敌方相等。",
    },
    {
        # 4k 指令：使所有敌方单位获得 -2/-2
        "name": "斩草除根", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [{"op": "debuff", "target": {"of": "enemies", "pick": "all"},
                         "atk": 2, "hp": 2}],
        "note": "使所有敌方单位获得 -2/-2",
        "fx_text": "使所有敌方单位获得 -2/-2。",
    },
    {
        # 1k1 战斗机 1/1  部署：若我方手牌数不大于敌方，抽一张指令
        "name": "P-1细雨海上巡逻机", "unit_type": R.UNIT_FIGHTER,
        "cost": 1, "op_cost": 1, "atk": 1, "hp": 1,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "if",
             "cond": {"count_scope": "ally_hand", "against": "enemy_hand", "op": "<="},
             "then": [{"op": "draw", "n": 1, "side": "self", "of_kind": "order"}]}]}],
        "note": "部署：若我方手牌数不大于敌方，抽一张指令",
        "fx_text": "部署：若我方手牌数不大于敌方，抽一张指令。",
    },
    {
        # 4k 指令：使一个敌方单位撤退（返回手牌），敌方随机弃一张牌
        "name": "共和国号", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "return_hand", "target": {"of": "enemies", "pick": "random"}},
            {"op": "discard_random", "n": 1, "side": "enemy"},
        ],
        "note": "使一个敌方单位撤退，敌方随机弃一张牌",
        "fx_text": "使一个敌方单位撤退，敌方随机弃一张牌。",
    },
    # ---- 2026-10-31 追加：白迁剩下的 5 个银卡槽位 ----
    {
        # 8k2 坦克 7/6  重甲 1；无法被敌方指令指向
        "name": "E-1苏利", "unit_type": R.UNIT_TANK,
        "cost": 8, "op_cost": 2, "atk": 7, "hp": 6,
        "keywords": [R.KW_ARMOR], "params": {R.KW_ARMOR: 1}, "aura": None,
        "untargetable_by_orders": True,
        "effects": [],
        "note": "重甲 1；无法被敌方指令指向",
        "fx_text": "无法被敌方指令指向。",
    },
    {
        # 5k3 坦克 6/5  重甲 1；无法被敌方指令指向
        "name": "勒克莱尔v2-w", "unit_type": R.UNIT_TANK,
        "cost": 5, "op_cost": 3, "atk": 6, "hp": 5,
        "keywords": [R.KW_ARMOR], "params": {R.KW_ARMOR: 1}, "aura": None,
        "untargetable_by_orders": True,
        "effects": [],
        "note": "重甲 1；无法被敌方指令指向",
        "fx_text": "无法被敌方指令指向。",
    },
    {
        # 3k 指令：移除卡组顶的白迁空军（从卡组顶往下找到的第一张，
        #         不要求卡组最顶上正好是），造成等同于其攻击力的伤害，
        #         随机分配至所有敌方目标（单位 + 总部）。
        # （原大累银卡「舍命进攻」，与「闪击战法」互换国家后改为本卡）
        "name": "空中火炮", "kind": R.KIND_ORDER, "cost": 3,
        "order_steps": [
            {"op": "deck_snipe", "country": "baqian",
             "category": "air", "damage": "split"},
        ],
        "note": "移除卡组顶的白迁空军，造成等同于其攻击力的伤害，随机分配至所有敌方目标",
        "fx_text": "移除卡组顶的白迁空军，造成等同于其攻击力的伤害，随机分配至所有敌方目标。",
    },
    {
        # 2k1 坦克 1/1  友方坦克部署时，使其降低 1 点行动花费
        "name": "苏尔轻型装甲指挥车", "unit_type": R.UNIT_TANK,
        "cost": 2, "op_cost": 1, "atk": 1, "hp": 1,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "ally_deploy", "steps": [
            {"op": "if",
             "cond": {"scope": "deployed", "field": "unit_type", "op": "==",
                      "value": "tank"},
             "then": [{"op": "op_cost", "delta": -1,
                       "target": {"of": "deployed"}}]}]}],
        "note": "友方坦克部署时，使其降低 1 点行动花费",
        "fx_text": "友方坦克部署时，使其降低 1 点行动花费。",
    },
    {
        # 3k 指令：开发一张白迁轻型战斗机或轰炸机；将一张「云天之王」加入手牌
        "name": "云天之上", "kind": R.KIND_ORDER, "cost": 3,
        "order_steps": [
            {"op": "develop", "country": "baqian",
             "unit_types": ["fighter", "bomber"], "weight_classes": ["light"]},
            {"op": "add_card", "card": "云天之王"},
        ],
        "note": "开发一张白迁轻型战斗机或轰炸机；将一张「云天之王」加入手牌",
        "fx_text": "开发一张白迁轻型战斗机或轰炸机。将一张「云天之王」加入手牌。",
    },
]

# 大累（＝德国）的 10 张银卡（特殊稀有度），由设计者逐张敲定（2026-11-13）。
MANUAL_SPECIAL_DALEI = [
    {
        # 4k 指令：所有友方单位 +3/+1，然后立即结束本回合
        "name": "暴风雨前的宁静", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "buff", "target": {"of": "allies", "pick": "all"},
             "atk": 3, "hp": 1},
            {"op": "end_turn_now"},
        ],
        "note": "使所有友方单位获得 +3/+1，然后立即结束回合",
        "fx_text": "使所有友方单位获得 +3/+1。结束回合。",
    },
    {
        # 1k 指令：开发一张大累轻型坦克；将一张「竞争战法」加入手牌
        # （原白迁银卡，与「舍命进攻」互换国家；描述同步改为大累）
        "name": "闪击战法", "kind": R.KIND_ORDER, "cost": 1,
        "order_steps": [
            {"op": "develop", "country": "dalei", "unit_types": ["tank"],
             "weight_classes": ["light"]},
            {"op": "add_card", "card": "竞争战法"},
        ],
        "note": "开发一张大累轻型坦克；将一张「竞争战法」加入手牌",
        "fx_text": "开发一张大累轻型坦克。将一张「竞争战法」加入手牌。",
    },
    {
        # 5k2 战斗机 5/5  友方回合中具有免疫
        "name": "Q207-a", "unit_type": R.UNIT_FIGHTER,
        "cost": 5, "op_cost": 2, "atk": 5, "hp": 5,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "turn_start", "steps": [
            {"op": "add_keyword", "target": "self",
             "keyword": R.KW_IMMUNE, "until": "end_of_turn"}]}],
        "note": "友方回合中，具有免疫（对手回合里不免疫）",
        "fx_text": "友方回合中，具有免疫。",
    },
    {
        # 4k2 步兵 5/6  守护；亡计：抽一张牌
        "name": "第二步兵团", "unit_type": R.UNIT_INFANTRY,
        "cost": 4, "op_cost": 2, "atk": 5, "hp": 6,
        "keywords": [R.KW_GUARD], "params": {}, "aura": None,
        "effects": [{"trigger": "death", "steps": [
            {"op": "draw", "n": 1, "side": "self"}]}],
        "note": "守护；亡计：抽一张牌",
        "fx_text": "亡计：抽一张牌。",
    },
    {
        # 3k1 步兵 3/4  闪击 冲击
        # 攻击并消灭敌方单位时：召集一张本单位复制（进支援阵线）并将其抑制
        "name": "第33空降连", "unit_type": R.UNIT_INFANTRY,
        "cost": 3, "op_cost": 1, "atk": 3, "hp": 4,
        "keywords": [R.KW_BLITZ, R.KW_SHOCK], "params": {}, "aura": None,
        "effects": [{"trigger": "attack_kill", "steps": [
            {"op": "summon", "card": "第33空降连", "n": 1},
            {"op": "inhibit", "target": {"of": "summoned", "pick": "all"}},
        ]}],
        "note": "闪击 冲击；攻击并消灭敌方单位时，召集一张本单位复制并将其抑制",
        "fx_text": "本单位攻击并消灭敌方单位时，召集一张本单位复制并将其抑制。",
    },
    {
        # 3k 指令：召集两个「第83侦察营」（直接加入我方支援阵线）
        "name": "必要侦查", "kind": R.KIND_ORDER, "cost": 3,
        "order_steps": [{"op": "summon", "card": "第83侦察营", "n": 2}],
        "note": "召集两个「第83侦察营」",
        "fx_text": "召集两个「第83侦察营」。",
    },
    {
        # 1k1 步兵 1/2  本单位受伤时，抽一张牌
        "name": "第83侦察营", "unit_type": R.UNIT_INFANTRY,
        "cost": 1, "op_cost": 1, "atk": 1, "hp": 2,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "damaged", "steps": [
            {"op": "draw", "n": 1, "side": "self"}]}],
        "note": "本单位受伤时，抽一张牌",
        "fx_text": "本单位受伤时，抽一张牌。",
    },
    {
        # 1k0 步兵 1/1  亡计：抽一张单位牌
        "name": "圣弗朗西斯科第五海军陆战队", "unit_type": R.UNIT_INFANTRY,
        "cost": 1, "op_cost": 0, "atk": 1, "hp": 1,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "death", "steps": [
            {"op": "draw", "n": 1, "side": "self", "of_kind": "unit"}]}],
        "note": "亡计：抽一张单位牌",
        "fx_text": "亡计：抽一张单位牌。",
    },
    {
        # 8k3 坦克 7/7  闪击；本单位攻击敌方总部时，获得 +1 行动花费
        "name": "虎王4型D", "unit_type": R.UNIT_TANK,
        "cost": 8, "op_cost": 3, "atk": 7, "hp": 7,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [{"trigger": "attack_hq", "steps": [
            {"op": "op_cost", "target": "self", "delta": 1}]}],
        "note": "闪击；本单位攻击敌方总部时，行动花费 +1（可叠加）",
        "fx_text": "本单位攻击敌方总部时，获得 +1 行动花费。",
    },
    {
        # 1k 指令：下个友方回合开始时，获得 10 个指挥点，对友方总部造成 5 点伤害
        "name": "梅福券", "kind": R.KIND_ORDER, "cost": 1,
        "order_steps": [{"op": "delay", "steps": [
            {"op": "gain_kredits", "n": 10},
            {"op": "damage_hq", "side": "self", "value": 5},
        ]}],
        "note": "下个友方回合开始时，获得10个指挥点，对友方总部造成5点伤害",
        "fx_text": "下个友方回合开始时，获得 10 个指挥点，对友方总部造成 5 点伤害。",
    },
]

# ---------------------------------------------------------------- 末国·特殊（银卡 10 张）
MANUAL_SPECIAL_MOGUO = [
    {
        # 4k 指令：消灭一个攻击力不小于 4 的敌方单位（指向）
        "name": "一日之师", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "destroy",
             "target": {"of": "enemies", "pick": "choose",
                        "filter": {"field": "atk", "op": ">=", "value": 4}}},
        ],
        "note": "消灭一个攻击力不小于4的敌方单位",
        "fx_text": "消灭一个攻击力不小于 4 的敌方单位。",
    },
    {
        # 3k 指令：压制一个敌方单位；若其具有全场最高攻击力（并列也算），将其消灭
        "name": "单刀直入", "kind": R.KIND_ORDER, "cost": 3,
        "order_steps": [
            {"op": "suppress", "target": {"of": "enemies", "pick": "choose"}},
            {"op": "if", "cond": {"is_max_atk_on_field": True},
             "then": [{"op": "destroy", "target": {"of": "last_targets"}}]},
        ],
        "note": "压制一个敌方单位，若其具有全场最高攻击力，将其消灭",
        "fx_text": "压制一个敌方单位。若其具有全场最高攻击力，将其消灭。",
    },
    {
        # 5k 指令：消灭一个敌方支援阵线单位（指向）
        "name": "电能鱼雷", "kind": R.KIND_ORDER, "cost": 5,
        "order_steps": [
            {"op": "destroy",
             "target": {"of": "enemies", "pick": "choose",
                        "line": "enemy_support"}},
        ],
        "note": "消灭一个敌方支援阵线单位",
        "fx_text": "消灭一个敌方支援阵线单位。",
    },
    {
        # 5k1 步兵 4/4：随机召集一个白迁空军；开发一张伊希维亚空军
        "name": "下海团", "unit_type": R.UNIT_INFANTRY,
        "cost": 5, "op_cost": 1, "atk": 4, "hp": 4,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "summon", "country": "baqian",
             "unit_types": [R.UNIT_FIGHTER, R.UNIT_BOMBER]},
            {"op": "develop", "country": "yixiwei",
             "unit_types": [R.UNIT_FIGHTER, R.UNIT_BOMBER]},
        ]}],
        "note": "部署：随机召集一个白迁空军；开发一张伊希维亚空军",
        "fx_text": "部署：随机召集一个白迁空军。开发一张伊希维亚空军。",
    },
    {
        # 2k1 步兵 4/3：随机弃一张牌，若其是具有山地的单位，本单位获得「山地」
        "name": "影2团", "unit_type": R.UNIT_INFANTRY,
        "cost": 2, "op_cost": 1, "atk": 4, "hp": 3,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "discard_random", "side": "self", "n": 1},
            {"op": "if", "cond": {"discarded_mountain_unit": True},
             "then": [{"op": "add_keyword", "target": "self",
                       "keyword": R.KW_MOUNTAIN}]},
        ]}],
        "note": "部署：随机弃一张牌，若其是具有山地的单位，获得「山地」",
        "fx_text": "部署：随机弃一张牌。若其是具有山地的单位，本单位获得「山地」。",
    },
    {
        # 6k1 步兵 2/5  伏击 守护
        # 部署：消灭一个敌方支援阵线单位（指向）
        "name": "第2快艇支队", "unit_type": R.UNIT_INFANTRY,
        "cost": 6, "op_cost": 1, "atk": 2, "hp": 5,
        "keywords": [R.KW_AMBUSH, R.KW_GUARD], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "destroy",
             "target": {"of": "enemies", "pick": "choose",
                        "line": "enemy_support"}},
        ]}],
        "note": "伏击 守护；部署：消灭一个敌方支援阵线单位",
        "fx_text": "伏击 守护。部署：消灭一个敌方支援阵线单位。",
    },
    {
        # 6k2 战斗机 5/6：对敌方总部造成的伤害翻倍
        "name": "马基-k2", "unit_type": R.UNIT_FIGHTER,
        "cost": 6, "op_cost": 2, "atk": 5, "hp": 6,
        "keywords": [], "params": {}, "aura": None,
        "damage_mul": {"mul": 2, "vs": ["hq"]},
        "effects": [],
        "note": "对敌方总部造成的伤害翻倍",
        "fx_text": "对敌方总部造成的伤害翻倍。",
    },
    {
        # 4k 指令：对一个敌方单位造成 3 点伤害；所有友方单位与友方总部获得 +3 防御力
        "name": "进攻殖民地", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "damage", "value": 3,
             "target": {"of": "enemies", "pick": "choose"}},
            {"op": "buff", "atk": 0, "hp": 3,
             "target": {"of": "allies", "pick": "all"}},
            {"op": "buff_hq", "side": "self", "hp": 3},
        ],
        "note": "对一个敌方单位造成3点伤害。使所有友方单位与友方总部获得+3防御力",
        "fx_text": "对一个敌方单位造成 3 点伤害。使所有友方单位与友方总部获得 +3 防御力。",
    },
    {
        # 2k1 战斗机 2/2：部署抽一张牌；友方总部获得 +1 防御力
        "name": "N2飞鸟", "unit_type": R.UNIT_FIGHTER,
        "cost": 2, "op_cost": 1, "atk": 2, "hp": 2,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "draw", "n": 1, "side": "self"},
            {"op": "buff_hq", "side": "self", "hp": 1},
        ]}],
        "note": "部署：抽一张牌。友方总部获得+1防御力",
        "fx_text": "部署：抽一张牌。友方总部获得 +1 防御力。",
    },
    {
        # 4k2 战斗机 3/4 闪击：本单位攻击敌方单位时，将其抑制
        "name": "N3秃鹰", "unit_type": R.UNIT_FIGHTER,
        "cost": 4, "op_cost": 2, "atk": 3, "hp": 4,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [{"trigger": "attack", "steps": [
            {"op": "inhibit", "target": {"of": "attack_target"}},
        ]}],
        "note": "闪击；本单位攻击敌方单位时，将其抑制",
        "fx_text": "本单位攻击敌方单位时，将其抑制。",
    },
]

# 拿加（＝俄罗斯）的 10 张银卡（特殊稀有度），由设计者逐张敲定。
# 「随机消灭一个友方单位」按既有口径不含自身（exclude_source）。
MANUAL_SPECIAL_NAJIA = [
    {
        # 3k2 战斗机 4/5  部署：随机消灭一个友方单位（不含自身）
        "name": "Su-30-92", "unit_type": R.UNIT_FIGHTER,
        "cost": 3, "op_cost": 2, "atk": 4, "hp": 5,
        "keywords": [], "params": {}, "aura": None,
        "effects": [{"trigger": "deploy", "steps": [
            {"op": "destroy", "target": {"of": "allies", "pick": "random",
                                         "exclude_source": True}}]}],
        "fx_text": "部署：随机消灭一个其他友方单位。",
        "note": "部署：随机消灭一个友方单位",
    },
    {
        # 6k2 坦克 5/6  重甲 1  守护
        "name": "T72现代", "unit_type": R.UNIT_TANK,
        "cost": 6, "op_cost": 2, "atk": 5, "hp": 6,
        "keywords": [R.KW_ARMOR, R.KW_GUARD],
        "params": {R.KW_ARMOR: 1}, "aura": None,
        "effects": [],
        "fx_text": "重甲 1：受到的对战伤害减少 1 点。守护：相邻的非守护单位与总部只能被轰炸机和火炮攻击。",
        "note": "重甲1；守护",
    },
    {
        # 4k 指令：抽 4 张牌，对友方总部造成 4 点伤害
        "name": "政策刚要", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "draw", "n": 4, "side": "self"},
            {"op": "damage_hq", "value": 4, "side": "self"},
        ],
        "fx_text": "抽 4 张牌。对友方总部造成 4 点伤害。",
        "note": "抽4张牌，对友方总部造成4点伤害",
    },
    {
        # 3k1 步兵 0/4  烟幕  友方回合开始时，抽一张单位
        "name": "动员者团", "unit_type": R.UNIT_INFANTRY,
        "cost": 3, "op_cost": 1, "atk": 0, "hp": 4,
        "keywords": [R.KW_SMOKE], "params": {}, "aura": None,
        "effects": [{"trigger": "turn_start", "steps": [
            {"op": "draw", "n": 1, "side": "self", "of_kind": "unit"}]}],
        "fx_text": "友方回合开始时，抽一张单位。",
        "note": "烟幕；友方回合开始时，抽一张单位",
    },
    {
        # 3k1 步兵 2/5  敌方回合中，友方总部具有免疫
        "name": "加里宁格勒第9师", "unit_type": R.UNIT_INFANTRY,
        "cost": 3, "op_cost": 1, "atk": 2, "hp": 5,
        "keywords": [], "params": {}, "aura": None,
        "hq_immune_enemy_turn": True,
        "effects": [],
        "fx_text": "敌方回合中，友方总部具有免疫（不会受到任何伤害）。",
        "note": "敌方回合中，友方总部具有免疫",
    },
    {
        # 2k0 坦克 2/2  闪击  亡计：对双方总部造成一点伤害
        "name": "T80", "unit_type": R.UNIT_TANK,
        "cost": 2, "op_cost": 0, "atk": 2, "hp": 2,
        "keywords": [R.KW_BLITZ], "params": {}, "aura": None,
        "effects": [{"trigger": "death", "steps": [
            {"op": "damage_hq", "value": 1, "side": "self"},
            {"op": "damage_hq", "value": 1, "side": "enemy"},
        ]}],
        "fx_text": "亡计：对双方总部各造成 1 点伤害。",
        "note": "闪击；亡计：对双方总部造成一点伤害",
    },
    {
        # 2k 指令：本回合，敌方单位被消灭时，抽一张牌
        "name": "拼死一搏", "kind": R.KIND_ORDER, "cost": 2,
        "order_steps": [
            {"op": "listen_this_turn", "trigger": "enemy_destroy",
             "steps": [{"op": "draw", "n": 1, "side": "self"}]},
        ],
        "fx_text": "本回合，敌方单位被消灭时，抽一张牌。",
        "note": "本回合，敌方单位被消灭时，抽一张牌",
    },
    {
        # 4k 指令：抽取等同于敌方单位数的卡牌
        "name": "以国之名", "kind": R.KIND_ORDER, "cost": 4,
        "order_steps": [
            {"op": "draw", "n_from": "enemy_unit_count", "side": "self"},
        ],
        "fx_text": "抽取等同于敌方单位数的卡牌。",
        "note": "抽取等同于敌方单位数的卡牌",
    },
    {
        # 3k1 炮兵 3/1  烟幕
        "name": "77毫米炮", "unit_type": R.UNIT_ARTILLERY,
        "cost": 3, "op_cost": 1, "atk": 3, "hp": 1,
        "keywords": [R.KW_SMOKE], "params": {}, "aura": None,
        "effects": [],
        "fx_text": "烟幕：无法被敌方单位攻击；移动或攻击后失去烟幕。",
        "note": "烟幕",
    },
    {
        # 2k 指令：使所有友方单位获得「本单位攻击并消灭敌方单位时，触发一次其他友方单位亡计」
        "name": "波斯走廊", "kind": R.KIND_ORDER, "cost": 2,
        "order_steps": [
            {"op": "unit_flag", "target": {"of": "allies", "pick": "all"},
             "flag": "ally_death_on_kill",
             "desc": "本单位攻击并消灭敌方单位时，触发一次其他友方单位亡计"},
        ],
        "fx_text": "使所有友方单位获得「本单位攻击并消灭敌方单位时，触发一次其他友方单位亡计」。",
        "note": "使所有友方单位获得本单位攻击并消灭敌方单位时触发一次其他友方单位亡计",
    },
]

# 手工卡注入表：(国家 code, 稀有度, 卡表)。按权重升序覆盖该国同稀有度的前 N 个槽位。
MANUAL_SPECS = [
    ("baqian", "elite", MANUAL_ELITE_BAQIAN),
    ("wuhei", "elite", MANUAL_ELITE_WUHEI),
    ("dalei", "elite", MANUAL_ELITE_DALEI),
    ("yixiwei", "elite", MANUAL_ELITE_YIXIWEI),
    ("najia", "elite", MANUAL_ELITE_NAJIA),
    ("moguo", "elite", MANUAL_ELITE_MOGUO),
    ("wuhei", "special", MANUAL_SPECIAL_WUHEI),
    ("baqian", "special", MANUAL_SPECIAL_BAQIAN),
    ("dalei", "special", MANUAL_SPECIAL_DALEI),
    ("moguo", "special", MANUAL_SPECIAL_MOGUO),
    ("najia", "special", MANUAL_SPECIAL_NAJIA),
    ("yixiwei", "special", MANUAL_SPECIAL_YIXIWEI),
]


# 「部署 / 亡计」不是词条，是效果触发词：早期生成池曾把它们当词条抽出来，
# 出卡前统一改写成等价的效果脚本（亡计 = 消灭时对随机敌方单位 1 点伤害，
# 部署 = 部署时抽 1 张），词条位上从此不再出现它们。
LEGACY_ABILITY_EFFECTS = {
    R.KW_DEPLOY: {"trigger": "deploy",
                  "steps": [{"op": "draw", "n": 1, "side": "self"}]},
    R.KW_DESTRUCTION: {"trigger": "death",
                       "steps": [{"op": "damage", "value": 1,
                                  "target": {"of": "enemies", "pick": "random"}}]},
}


def split_ability_keywords(kws, params=None):
    """把词条位里的「部署 / 亡计」摘出来 → (剩余词条, 等价效果脚本)"""
    keep, extra = [], []
    for k in (kws or []):
        fx = LEGACY_ABILITY_EFFECTS.get(k)
        if fx is None:
            keep.append(k)
        else:
            extra.append({"trigger": fx["trigger"],
                          "steps": [dict(s) for s in fx["steps"]]})
    p = {k: v for k, v in (params or {}).items() if k in keep}
    return keep, extra


def direct_target_steps(steps, text=""):
    """
    「没写随机 = 指向」：卡面文案里没有「随机」的效果，把随机选目标改成
    pick="choose"（打出时由玩家点选，场上没有合法目标就无事发生）。
    """
    if "随机" in (text or ""):
        return steps

    def walk(lst):
        out = []
        # 这些 op 没有「随机选场上目标」的语义，不该被改成玩家指向
        NO_PICK_OPS = {"summon", "develop", "draw", "draw_until",
                       "buff_hand", "hand_op_cost", "count_then",
                       "destroy_self", "copy_chosen_to_deck",
                       "op_cost_zero_this_turn", "copy_to_deck"}
        for st in lst or []:
            s = dict(st)
            tgt = s.get("target")
            # 语境回指（刚召集/刚抽到/上一步目标）不是玩家可点选的候选
            CONTEXT_OFS = {"summoned", "last_summoned", "last_targets",
                           "last_drawn", "developed", "moved",
                           "adjacent_last_destroyed", "choice_hand_or_unit"}
            if (s.get("op") not in NO_PICK_OPS and isinstance(tgt, dict)
                    and tgt.get("pick", "random") == "random"
                    and tgt.get("of") not in CONTEXT_OFS):
                s["target"] = {**tgt, "pick": "choose"}
            for k in ("then", "else", "on_kill"):
                if s.get(k):
                    s[k] = walk(s[k])
            out.append(s)
        return out

    return walk(steps)


# ------------------------------------------------------------------ 生成器
class CardPoolGenerator:
    def __init__(self, seed: int = 2039):
        self.rng = random.Random(seed)
        self.cards: list = []
        self._name_seen: set = set()
        self._vanilla_seq: dict = {}      # (国家, 单位类型) -> 已用番号序号

    # ---------------- 名称 ----------------
    def _unique(self, base: str) -> str:
        if base not in self._name_seen:
            self._name_seen.add(base)
            return base
        i = 2
        while f"{base} {i}" in self._name_seen:
            i += 1
        nm = f"{base} {i}"
        self._name_seen.add(nm)
        return nm

    def _unit_name(self, nat: dict, ut: str, rarity: str) -> str:
        """卡名前缀一律用国家名（简称），不再叠军名/称号这类花哨修饰"""
        short = nat["short"]
        noun = self.rng.choice(UNIT_NOUNS[ut])
        if rarity == "elite":
            return self._unique(f"{short}·{self.rng.choice(ELITE_TITLES)}{noun}")
        if rarity == "special":
            return self._unique(f"{short}·{self.rng.choice(SPECIAL_TITLES)}{noun}")
        return self._unique(f"{short}·第{self.rng.randint(1, 399)}{noun}")

    def _order_name(self, nat: dict, rarity: str) -> str:
        """指令卡名：国家 · 行动代号（不额外带稀有度后缀标签）"""
        # 先换用其它代号，实在重名才加序号（避免「焦土令 2」这种名字）
        for _ in range(4):
            n = self.rng.choice(ORDER_NOUNS)
            nm = f"{nat['short']}·{n}"
            if nm not in self._name_seen:
                return self._unique(nm)
        return self._unique(f"{nat['short']}·{self.rng.choice(ORDER_NOUNS)}")

    def _counter_name(self, nat: dict) -> str:
        return self._unique(f"{nat['short']}·{self.rng.choice(COUNTER_NOUNS)}")

    # ---------------- 数值 ----------------
    def _cost(self, weight: float) -> int:
        return self.rng.choice(COST_TABLE[weight])

    def _stats(self, cost: int, ut: str, rarity: str, tier: str, weight: float,
               kws=None, params=None, effs=None) -> tuple:
        """
        数值 = 白板手感表当标尺 + 稀有度加成 + 国家等级加成 − 词条/效果折价。
        不再用「费用 × 2 + 1」那条公式：身材的手感由白板表逐格定，
        带词条或效果的卡按 KEYWORD_VALUE / EFFECT_DISCOUNT 折掉一点身材。
        """
        cl = CC.UNIT_CLASS[ut]
        base_a, base_h, _ = V.vanilla_stats(ut, cost)
        discount = 0.0
        for k in (kws or []):
            v = CC.KEYWORD_VALUE.get(k, 1.0)
            if k == R.KW_ARMOR:
                v *= int((params or {}).get(k, 1))
            discount += v
        discount *= CC.KEYWORD_DISCOUNT_MUL
        if effs:
            discount += CC.EFFECT_DISCOUNT
        budget = (base_a + base_h) + cl["rarity_bonus"][rarity] + TIER_STAT_BONUS.get(tier, 0) - discount
        budget = round(budget * CC.WEIGHT_TIER[weight]["budget_mul"] * cl["budget_mul"])
        budget = max(budget, cost + 2)  # 数值地板，避免低费废卡
        atk = max(1, round(budget * cl["atk_bias"]))
        hp = max(1, budget - atk)
        return atk, hp

    def _force_keyword(self, ut: str, rarity: str) -> tuple:
        """
        强制补一个关键词。用于「5 费以上不允许出白板」：
        高费卡如果既没抽到词条也没抽到效果，也必须带一个关键词——
        越贵的牌越要有「说法」。
        """
        allowed = [k for k, ok in R.KW_ALLOWED_TYPES.items() if ut in ok]
        wish = [k for k in CC.KEYWORD_POOL[rarity] if k in allowed] or allowed
        k = self.rng.choice(wish)
        params = {k: self.rng.randint(1, 3)} if k == R.KW_ARMOR else {}
        return [k], params

    def _keywords(self, ut: str, rarity: str) -> tuple:
        """关键词按稀有度公共池抽取（不区分单位类型），再与该类型允许列表求交集"""
        allowed = [k for k, ok in R.KW_ALLOWED_TYPES.items() if ut in ok]
        wish = [k for k in CC.KEYWORD_POOL[rarity] if k in allowed]
        if not wish:
            wish = allowed
        n = CC.keyword_count(rarity, self.rng)
        chosen, params = [], {}
        for _ in range(n):
            cand = [k for k in wish if k not in chosen]
            if not cand:
                cand = [k for k in allowed if k not in chosen]
            if not cand:
                break
            k = self.rng.choice(cand)
            # 守护 与 烟幕 互斥
            if k == R.KW_SMOKE and R.KW_GUARD in chosen:
                continue
            if k == R.KW_GUARD and R.KW_SMOKE in chosen:
                continue
            chosen.append(k)
            if k == R.KW_ARMOR:
                params[k] = self.rng.randint(1, 3)
        return chosen, params

    # ---------------- 效果脚本 ----------------
    def _effects(self, rarity: str, weight: float, ut: str) -> list:
        """按稀有度公共效果池生成 部署 / 亡计 / 抽取 脚本（不区分单位类型）"""
        if self.rng.random() > CC.eff_rate(rarity):
            return []
        kinds = CC.EFFECT_POOL[rarity]
        if not kinds:
            return []
        k = self.rng.choice(kinds)
        fn = CC.EFFECT_BUILDERS.get(k)
        if fn is None:
            return []
        trigger, steps = fn(int(weight), self.rng, rarity)
        return [{"trigger": trigger, "steps": steps}]

    # ---------------- 白板单位 ----------------
    def _make_vanilla(self, nat: dict, weight: float, ut: str, cost: int, idx: int) -> dict:
        """
        KARDS 式白板单位：无关键词、无效果、纯身材。
        数值与行动花费完全取自 vanilla.OP_COST / vanilla_stats（照搬 KARDS 基准线）。
        """
        atk, hp, op_cost = V.vanilla_stats(ut, cost, self.rng)
        key = (nat["code"], ut)
        seq = self._vanilla_seq.get(key, 0)
        self._vanilla_seq[key] = seq + 1
        spec = R.UNIT_TYPES[ut]
        card = {
            "id": f"{nat['code']}_w{int(weight)}_{'standard'}_{idx:02d}",
            "name": self._unique(V.vanilla_name(nat, ut, seq)),
            "country": nat["code"], "country_name": nat["name"], "tier": nat["tier"],
            "weight": weight, "rarity": "standard",
            "kind": R.KIND_UNIT, "unit_type": ut, "unit_type_name": spec["name"],
            "cost": cost, "op_cost": op_cost, "atk": atk, "hp": hp,
            "keywords": [], "params": {},
            "text": f"{spec['desc']}（白板：无关键词、无效果）",
            "order_effect": None, "cm_trigger": None, "effects": [],
            "vanilla": True,
        }
        # 卡名带「山地」的白板自动获得「山地」词条（不再是纯白板）
        if "山地" in card["name"]:
            card["keywords"] = [R.KW_MOUNTAIN]
            card["text"] = (f"{spec['desc']} 山地："
                            f"{R.KEYWORDS[R.KW_MOUNTAIN]['desc'].rstrip('。')}")
        return card

    # ---------------- 单卡 ----------------
    def _make_unit(self, nat: dict, weight: float, rarity: str, idx: int) -> dict:
        tier = nat["tier"]
        # 优先本国家擅长兵种
        ut = (self.rng.choice(nat["focus"]) if self.rng.random() < 0.55
              else self.rng.choice(R.UNIT_TYPE_LIST))
        cost = self._cost(weight)
        # 白板只到 4 费：5 费以上必定带词条或效果
        can_vanilla = cost <= V.MAX_VANILLA_COST
        # 普通卡按权重比例替换为 KARDS 白板单位
        if rarity == "standard" and can_vanilla and self.rng.random() < V.vanilla_rate(weight):
            return self._make_vanilla(nat, weight, ut, cost, idx)
        # 先定词条与效果，再按它们折算身材
        kws, params = self._keywords(ut, rarity)
        effs = self._effects(rarity, weight, ut)
        # 普通卡抽不到任何词条/效果 → 它就是白板（不该出现「没词条却比白板壮」的卡）
        if rarity == "standard" and not kws and not effs:
            if can_vanilla:
                return self._make_vanilla(nat, weight, ut, cost, idx)
            kws, params = self._force_keyword(ut, rarity)
        atk, hp = self._stats(cost, ut, rarity, tier, weight, kws, params, effs)
        # 身材按原始词条折算完再拆：「部署 / 亡计」移到效果位上（等价脚本，数值不变）
        kws, ability_effs = split_ability_keywords(kws, params)
        if ability_effs:
            effs = ability_effs + effs
        spec = R.UNIT_TYPES[ut]
        op_cost = CC.WEIGHT_TIER[weight]["op_cost"]
        nm = self._unit_name(nat, ut, rarity)
        # 卡名带「山地」的单位自动获得「山地」词条（不进随机池，只认名字）
        if "山地" in nm and R.KW_MOUNTAIN not in kws:
            kws.append(R.KW_MOUNTAIN)
        text = spec["desc"]
        if kws:
            text += " " + "；".join(
                f"{R.KW_NAME[k]}{' ' + str(params[k]) if k in params else ''}"
                f"：{R.KEYWORDS[k]['desc'].rstrip('。')}"
                for k in kws) + "。"
        if effs:
            text += " " + E.describe_effects(effs)
        return {
            "id": f"{nat['code']}_w{int(weight)}_{rarity}_{idx:02d}",
            "name": nm,
            "country": nat["code"], "country_name": nat["name"], "tier": tier,
            "weight": weight, "rarity": rarity,
            "kind": R.KIND_UNIT, "unit_type": ut, "unit_type_name": spec["name"],
            "cost": cost, "op_cost": op_cost, "atk": atk, "hp": hp,
            "keywords": kws, "params": params,
            "text": text, "order_effect": None, "cm_trigger": None,
            "effects": effs,
        }

    def _make_order(self, nat: dict, weight: float, rarity: str, idx: int) -> dict:
        # 按分类总表的稀有度权重挑一个效果类别（跳费/炸槽只在高稀有度出现）
        keys = list(CC.ORDER_CLASS)
        ws = [CC.ORDER_CLASS[k]["rar_w"][rarity] for k in keys]
        if sum(ws) <= 0:
            ws = [1] * len(keys)
        key = self.rng.choices(keys, weights=ws, k=1)[0]
        cl = CC.ORDER_CLASS[key]
        base_p = cl["param"][weight]
        p = base_p
        jitter = {"elite": 2, "special": 1, "limited": 0, "standard": 0}[rarity]
        if max(cl["param"].values()) > 0:      # 有参数的类别才随稀有度增强
            p += self.rng.randint(0, jitter)
        cost = cl["cost"][weight] + (p - base_p) + (1 if rarity in ("elite", "special") else 0)
        cost = max(1, min(11, cost))
        text = cl["text"].format(p=p)
        return {
            "id": f"{nat['code']}_w{int(weight)}_{rarity}_{idx:02d}",
            "name": self._order_name(nat, rarity),
            "country": nat["code"], "country_name": nat["name"], "tier": nat["tier"],
            "weight": weight, "rarity": rarity,
            "kind": R.KIND_ORDER, "unit_type": None, "unit_type_name": R.KIND_NAME[R.KIND_ORDER],
            "cost": cost, "op_cost": 0, "atk": 0, "hp": 0,
            "keywords": [], "params": {},
            "text": text,
            "order_effect": {"key": key, "target": cl["target"], "param": p},
            "cm_trigger": None, "effects": [],
        }

    def _make_counter(self, nat: dict, weight: float, rarity: str, idx: int) -> dict:
        key = self.rng.choice(list(CC.COUNTER_CLASS))
        cl = CC.COUNTER_CLASS[key]
        base_p = cl["param"][weight]
        p = base_p
        jitter = {"elite": 1, "special": 1, "limited": 0, "standard": 0}[rarity]
        if max(cl["param"].values()) > 0:
            p += self.rng.randint(0, jitter)
        cost = cl["cost"][weight] + (p - base_p)
        cost = max(1, min(9, cost))
        return {
            "id": f"{nat['code']}_w{int(weight)}_{rarity}_{idx:02d}",
            "name": self._counter_name(nat),
            "country": nat["code"], "country_name": nat["name"], "tier": nat["tier"],
            "weight": weight, "rarity": rarity,
            "kind": R.KIND_COUNTER, "unit_type": None, "unit_type_name": R.KIND_NAME[R.KIND_COUNTER],
            "cost": cost, "op_cost": 0, "atk": 0, "hp": 0,
            "keywords": [], "params": {},
            "text": f"反制：{cl['desc']}，{cl['text'].format(p=p)}",
            "order_effect": None,
            "cm_trigger": {"key": key, "param": p}, "effects": [],
        }

    # ---------------- 手工指定卡覆盖 ----------------
    def _manual_card(self, old: dict, spec: dict) -> dict:
        """按手抄数值生成一张卡（单位 / 指令 / 反制），沿用原槽位的 id / 国家 / 权重"""
        kind = spec.get("kind", R.KIND_UNIT)
        if kind == R.KIND_COUNTER:
            return self._manual_counter(old, spec)
        return (self._manual_unit(old, spec) if kind == R.KIND_UNIT
                else self._manual_order(old, spec))

    def _manual_counter(self, old: dict, spec: dict) -> dict:
        """手抄的反制卡：cm_trigger 直接指定触发事件（enemy_order / enemy_deploy / enemy_attack）"""
        trig = spec["cm_trigger"]
        cl = CC.COUNTER_CLASS.get(trig["key"], {})
        if cl:
            text = f"反制：{cl['desc']}，{cl['text'].format(p=trig.get('param', 0))}"
        else:
            text = "反制。"
        card = dict(old)
        card.update({
            "name": self._prefixed(old, spec["name"]),
            "kind": R.KIND_COUNTER, "unit_type": None,
            "unit_type_name": R.KIND_NAME[R.KIND_COUNTER],
            "cost": spec["cost"], "op_cost": 0, "atk": 0, "hp": 0,
            "keywords": [], "params": {},
            "text": spec.get("fx_text") or text,
            "order_effect": None, "cm_trigger": dict(trig), "effects": [],
            "aura": None, "aura_text": "", "damage_mul": None,
            "vanilla": False, "manual": True,
        })
        return card

    def _manual_order(self, old: dict, spec: dict) -> dict:
        """手抄的指令卡：效果用完整脚本（order_steps）描述；
        带 choices 时为「抉择」卡，打出时由玩家选一个模式。"""
        steps = spec.get("order_steps") or []
        choices = spec.get("choices")
        # fx_text：设计者可直接指定卡面效果文案（自动描述偏机器味时用它）
        if spec.get("fx_text"):
            text = spec["fx_text"]
        elif choices:
            text = "抉择：" + " 或 ".join(o["label"] for o in choices) + "。"
        else:
            text = E.describe_effects([{"trigger": "use", "steps": steps}])
        # 「没写随机 = 指向」：按卡面文案决定这段效果是随机还是玩家点选
        if choices:
            choices = [{**o, "steps": direct_target_steps(o.get("steps") or [], text)}
                       for o in choices]
        else:
            steps = direct_target_steps(steps, text)
        card = dict(old)
        card.update({
            "name": self._prefixed(old, spec["name"]),
            "kind": R.KIND_ORDER, "unit_type": None, "unit_type_name": "",
            "cost": spec["cost"], "op_cost": 0, "atk": 0, "hp": 0,
            "keywords": [], "params": {},
            "text": text, "aura": None, "aura_text": "",
            "effects": [], "order_effect": None,
            "order_steps": steps or None, "choices": choices,
            "cm_trigger": None, "vanilla": False, "manual": True,
        })
        return card

    def _prefixed(self, old: dict, name: str) -> str:
        """卡名统一带国家名前缀"""
        short = NATION_SHORT.get(old["country"], old.get("country_name", ""))
        return name if name.startswith(short) else f"{short}·{name}"

    def _manual_unit(self, old: dict, spec: dict) -> dict:
        """按手抄数值生成一张单位卡，沿用原槽位的 id / 国家 / 权重"""
        ut = spec["unit_type"]
        s = R.UNIT_TYPES[ut]
        # 「部署 / 亡计」写成关键词也照收 —— 它们其实效果触发词，自动挪到效果位
        kws, ability_effs = split_ability_keywords(spec["keywords"], spec["params"])
        effs = ability_effs + [dict(e) for e in spec["effects"]]
        # 「没写随机 = 指向」：卡面文案（fx_text）里没有「随机」的部署效果，
        # 改成由玩家点选目标；文案里写了「随机」的保持随机。
        fx = spec.get("fx_text")
        if fx is not None:
            effs = [({**e, "steps": direct_target_steps(e.get("steps") or [], fx)}
                     if e.get("trigger") in ("deploy", "use") else e)
                    for e in effs]
        text = s["desc"]
        for k in kws:
            p = spec["params"].get(k)
            text += f" {R.KW_NAME[k]}{' ' + str(p) if p else ''}：{R.KEYWORDS[k]['desc'].rstrip('。')}。"
        if spec.get("aura"):
            text += f" {E.describe_aura(spec['aura'])}。"
        if spec.get("damage_mul"):
            text += f" {E.describe_damage_mul(spec['damage_mul'])}。"
        if spec.get("pierce_armor"):
            text += " 本单位攻击时无视重甲。"
        if spec.get("vs_air_atk"):
            text += f" 对抗空军时具有 +{spec['vs_air_atk']} 攻击力（主动攻击与反击都算）。"
        if spec.get("vs_type_bonus"):
            vb = spec["vs_type_bonus"]
            tns = "、".join(R.unit_type_name(x) for x in vb.get("unit_types") or [])
            text += (f" 对{tns}造成的伤害 +{vb.get('bonus', 0)}"
                     f"（主动攻击与反击都算）。")
        if spec.get("untargetable_by_orders"):
            text += " 无法被敌方指令指向。"
        if spec.get("untargetable_in_support"):
            text += " 本单位在支援阵线时无法被攻击。"
        if spec.get("hand_cost_aura"):
            hc = spec["hand_cost_aura"]
            nat = NATION_SHORT.get(old["country"], old.get("country_name", ""))
            who = f"友方非{nat}卡" if hc.get("exclude_own_country") else "友方卡"
            if hc.get("only_tags"):
                tag_cn = {"gen5": "五代机"}.get(hc["only_tags"][0], hc["only_tags"][0])
                who = "友方" + tag_cn + "卡"
            if hc.get("only_country"):
                who = "友方" + NATION_SHORT.get(hc["only_country"], hc["only_country"]) + who.replace("友方", "", 1)
            v = int(hc.get("cost", 0))
            sign = "+" if v >= 0 else ""
            text += f" {who}获得 {sign}{v} 花费。"
        if spec.get("hq_immune_enemy_turn"):
            text += " 敌方回合中，友方总部具有免疫。"
        if spec.get("if_undamaged"):
            iu = spec["if_undamaged"]
            bits = []
            if iu.get("atk"):
                bits.append(f"+{iu['atk']} 攻击力")
            for k in (iu.get("keywords") or []):
                bits.append(f"「{R.KW_NAME.get(k, k)}」")
            if bits:
                text += f" 若本单位未受伤，具有{'和'.join(bits)}。"
        if effs:
            text += " " + (spec.get("fx_text") or E.describe_effects(effs))
        card = dict(old)
        card.update({
            "name": self._prefixed(old, spec["name"]),
            "kind": R.KIND_UNIT, "unit_type": ut, "unit_type_name": s["name"],
            "cost": spec["cost"], "op_cost": spec["op_cost"],
            "atk": spec["atk"], "hp": spec["hp"],
            "keywords": kws, "params": {k: v for k, v in spec["params"].items()
                                       if k in kws},
            "text": text, "aura": spec.get("aura"),
            "aura_text": E.describe_aura(spec["aura"]) if spec.get("aura") else "",
            "damage_mul": spec.get("damage_mul"),
            "pierce_armor": bool(spec.get("pierce_armor")),
            "vs_air_atk": int(spec.get("vs_air_atk", 0) or 0),
            "vs_type_bonus": spec.get("vs_type_bonus"),
            "untargetable_by_orders": bool(spec.get("untargetable_by_orders")),
            "untargetable_in_support": bool(spec.get("untargetable_in_support")),
            "if_undamaged": spec.get("if_undamaged"),
            "hand_cost_aura": spec.get("hand_cost_aura"),
            # 「敌方回合中，友方总部具有免疫」（加里宁格勒第9师一类）
            "hq_immune_enemy_turn": bool(spec.get("hq_immune_enemy_turn")),
            # once_per_turn 等脚本级标记必须整段保留，只复制 trigger/steps 会丢
            "effects": effs,
            "order_effect": None, "cm_trigger": None,
            "vanilla": False, "manual": True,
        })
        return card

    def _inject_manual(self):
        """把手工指定的卡写进对应国家/稀有度的前 N 个槽位（按权重升序）"""
        for code, rarity, lst in MANUAL_SPECS:
            slots = sorted([c for c in self.cards
                            if c["country"] == code and c["rarity"] == rarity],
                           key=lambda c: (c["weight"], c["id"]))
            for spec, slot in zip(lst, slots):
                i = self.cards.index(slot)
                self.cards[i] = self._manual_card(slot, spec)

    # ---------------- 主流程 ----------------
    def generate(self) -> list:
        self.cards = []
        for nat in C.ALL_NATIONS:
            idx = 0
            for w in R.WEIGHTS:
                for rarity, cnt in C.quota(nat["tier"], w).items():
                    for _ in range(cnt):
                        idx += 1
                        if self.rng.random() < KIND_UNIT_P[rarity]:
                            card = self._make_unit(nat, w, rarity, idx)
                        elif self.rng.random() < 0.7:
                            card = self._make_order(nat, w, rarity, idx)
                        else:
                            card = self._make_counter(nat, w, rarity, idx)
                        self.cards.append(card)
            # 主国总部
            if nat["tier"] == R.TIER_MAIN:
                self.cards.append({
                    "id": f"hq_{nat['code']}",
                    "name": f"{nat['name']}总指挥部",
                    "country": nat["code"], "country_name": nat["name"], "tier": nat["tier"],
                    "weight": 0.0, "rarity": "standard",
                    "kind": R.KIND_HQ, "unit_type": None, "unit_type_name": "总部",
                    "cost": 0, "op_cost": 0, "atk": 0, "hp": R.HQ_DEFENSE,
                    "keywords": [], "params": {},
                    "text": f"总部，{R.HQ_DEFENSE} 点防御力。总部位于支援阵线中央，不算作单位。",
                    "order_effect": None, "cm_trigger": None, "effects": [],
                })
        self._inject_manual()
        self._inject_kl3()
        self._tag_gen5()
        return self.cards

    def _inject_kl3(self):
        """多伦飞鱼KL3：用户指定替换伊希维亚 w3 的「战略撤退」普通卡，
        1k1 1/3 战斗机（普通档，可正常抽到与构筑，不是衍生卡）。"""
        for i, c in enumerate(self.cards):
            if c["id"] == "yixiwei_w3_standard_30":
                ut = R.UNIT_FIGHTER
                self.cards[i] = {
                    **c,
                    "name": "伊希维亚·多伦飞鱼KL3",
                    "kind": R.KIND_UNIT, "unit_type": ut,
                    "unit_type_name": R.unit_type_name(ut),
                    "cost": 1, "op_cost": 1, "atk": 1, "hp": 3,
                    "keywords": [], "params": {}, "text": "战斗机：可攻击任意阵线。",
                    "effects": [], "aura": None, "aura_text": "",
                    "order_effect": None, "cm_trigger": None,
                    "vanilla": False, "manual": True,
                }
                return

    def _tag_gen5(self):
        """伊希维亚「五代机」体系：全部伊希维亚战斗机 + 多伦飞鱼KL3 打 gen5 标签。
        皇家空军地勤的减费光环、CL台风90 的开发都按此标签筛选。"""
        for c in self.cards:
            if c.get("country") == "yixiwei" and c.get("unit_type") == R.UNIT_FIGHTER:
                tags = list(c.get("tags") or [])
                if "gen5" not in tags:
                    tags.append("gen5")
                c["tags"] = tags


def build(seed: int = 2039) -> list:
    return CardPoolGenerator(seed).generate()


def save(path: str, seed: int = 2039) -> list:
    cards = build(seed)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cards, f, ensure_ascii=False, indent=1)
    return cards


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "..", "..", "data", "cards_v2.json")
    cs = save(out)
    print("生成卡牌:", len(cs))
    from collections import Counter
    print("按种类:", Counter(c["kind"] for c in cs))
    print("按等级:", Counter(c["tier"] for c in cs))
    for c in cs[:3]:
        print(json.dumps(c, ensure_ascii=False))
