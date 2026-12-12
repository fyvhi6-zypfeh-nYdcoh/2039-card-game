# -*- coding: utf-8 -*-
"""
2039 v2 通用效果引擎
====================
卡上的「效果脚本」是一个 JSON 结构，由 触发器 + 步骤 组成：

    effects = [
        {"trigger": "deploy", "steps": [...]},   # 部署时
        {"trigger": "death",  "steps": [...]},   # 亡计：被消灭时
        {"trigger": "draw",   "steps": [...]},   # 抽取：这张牌被抽到手牌时
    ]

步骤（step）支持的 op：
    draw            抽牌            {"op":"draw","n":1,"side":"self"|"enemy"}
    discard_random  随机弃手牌      {"op":"discard_random","n":1,"side":"enemy"}
    buff            +X/+Y           {"op":"buff","target":<sel>,"atk":1,"hp":3}
    debuff          -X/-Y           {"op":"debuff","target":<sel>,"atk":1,"hp":1}
    damage          造成伤害        {"op":"damage","target":<sel>,"value":2}
    heal           治疗            {"op":"heal","target":<sel>,"value":2}
    destroy        消灭            {"op":"destroy","target":<sel>}
    add_keyword    获得关键词      {"op":"add_keyword","target":<sel>,"keyword":"guard"}
    armor_mod      增减重甲        {"op":"armor_mod","target":<sel>,"value":-1}
                                  数值钳制 0~3，减到 0 时移除重甲关键词
    grant          授予效果        {"op":"grant","where":"deck_top_unit","trigger":"draw","steps":[...]}
    gain_kredits   临时指挥点      {"op":"gain_kredits","n":1}
    gain_slot      （效果·非词条）  {"op":"gain_slot","n":1,"side":"self"}  自己的指挥点上限永久 +N
    destroy_slot   （效果·非词条）  {"op":"destroy_slot","n":1,"side":"enemy"}  敌方的指挥点上限永久 -N
    damage_hq      伤害总部        {"op":"damage_hq","value":2,"side":"enemy"}
    heal_hq        治疗总部        {"op":"heal_hq","value":2,"side":"self"}
    develop        开发            {"op":"develop","country":"baqian","unit_types":["tank"],
                                    "weight_classes":["medium","heavy"]}
                                  从卡池随机一张符合条件的卡加入手牌（与抽牌无关）
    add_card       加入衍生卡      {"op":"add_card","card":"竞争战法"}
                                  衍生卡抽不到也带不了，只能被点名获得
    hq_grant       总部获得能力    {"op":"hq_grant","trigger":"ally_deploy","desc":"...",
                                    "steps":[...]}  本局持续的全局能力
    if             条件分支        {"op":"if","cond":<cond>,"then":[...],"else":[...]}

目标选择器 <sel>：
    "self" | "random_ally" | "random_enemy" | "random_any"
    或 {"of":"allies"|"enemies"|"any"|"self", "filter":<cond>, "pick":"random"|"all"|"strongest"|"weakest"}
    可选键：category=陆军/空军、keyword=按关键词筛（如守护）、damaged=仅受伤单位、line=阵线

条件 <cond>（可用于 if，也可用于 filter）：
    {"scope":"allies"|"enemies"|"any"|"self"|"ally_hand"|"enemy_hand",
     "field":"atk"|"hp"|"cost"|"op_cost"|"unit_type"|"kind"|"rarity"|"max_hp",
     "op":"<="|">="|"=="|"!="|"<"|">"|"in",
     "value": 4,
     "min": 1,        # 至少几个满足（默认 1）
     "all": false}    # 是否要求全部满足
"""

import random

from . import rules as R

MAX_CHAIN = 6           # 效果链最大递归深度（防抽牌链无限循环）

# ------------------------------------------------------------------ 衍生卡
# 只能通过特定卡牌获得（既抽不到也不能携带），因此不进卡池，
# 只在被点名时（add_card）生成一份副本加入手牌。
DERIVATIVE_CARDS = {
    "竞争战法": {
        "id": "drv_dalei_jingzheng", "name": "大累·竞争战法",
        "country": "dalei", "country_name": "大累", "tier": "main", "weight": 1.0,
        "rarity": "special", "kind": R.KIND_ORDER, "unit_type": None,
        "unit_type_name": "", "cost": 3, "op_cost": 0, "atk": 0, "hp": 0,
        "keywords": [], "params": {}, "aura": None, "aura_text": "",
        "damage_mul": None, "pierce_armor": False, "vs_air_atk": 0,
        "text": "开发一张大累中型或重型坦克。使友方总部获得"
                "「友方坦克部署时，使其获得 +1/+1」。",
        "effects": [], "order_effect": None, "cm_trigger": None,
        "order_steps": [
            {"op": "develop", "country": "dalei", "unit_types": ["tank"],
             "weight_classes": ["medium", "heavy"]},
            {"op": "hq_grant", "trigger": "ally_deploy",
             "desc": "友方坦克部署时，使其获得 +1/+1",
             "steps": [{"op": "if",
                        "cond": {"scope": "deployed", "field": "unit_type",
                                 "op": "==", "value": "tank"},
                        "then": [{"op": "buff", "target": {"of": "deployed"},
                                  "atk": 1, "hp": 1}]}]},
        ],
        "vanilla": False, "manual": True, "derivative": True,
    },
    "云天之王": {
        "id": "drv_baqian_yuntian", "name": "白迁·云天之王",
        "country": "baqian", "country_name": "白迁", "tier": "main", "weight": 1.0,
        "rarity": "special", "kind": R.KIND_ORDER, "unit_type": None,
        "unit_type_name": "", "cost": 4, "op_cost": 0, "atk": 0, "hp": 0,
        "keywords": [], "params": {}, "aura": None, "aura_text": "",
        "damage_mul": None, "pierce_armor": False, "vs_air_atk": 0,
        "text": "开发一张白迁中型或重型战斗机或轰炸机。使友方总部获得"
                "「友方空军部署时，使其获得闪击」。",
        "effects": [], "order_effect": None, "cm_trigger": None,
        "order_steps": [
            {"op": "develop", "country": "baqian",
             "unit_types": ["fighter", "bomber"],
             "weight_classes": ["medium", "heavy"]},
            {"op": "hq_grant", "trigger": "ally_deploy",
             "desc": "友方空军部署时，使其获得闪击",
             "steps": [{"op": "if",
                        "cond": {"scope": "deployed", "field": "unit_type",
                                 "op": "in",
                                 "value": ["fighter", "bomber", "helicopter"]},
                        "then": [{"op": "add_keyword",
                                  "target": {"of": "deployed"},
                                  "keyword": R.KW_BLITZ}]}]},
        ],
        "vanilla": False, "manual": True, "derivative": True,
    },
}

# ------------------------------------------------------------------ 字段取值
def _field(unit, card, field):
    if field == "atk":
        return unit.atk if unit else 0
    if field == "hp":
        return unit.hp if unit else 0
    if field == "max_hp":
        return unit.max_hp if unit else 0
    if field == "op_cost":
        return unit.op_cost if unit else card.get("op_cost", 0)
    if field == "unit_type":
        return (unit.unit_type if unit else None) or card.get("unit_type")
    if field == "cost":
        return card.get("cost", 0)
    if field == "kind":
        return card.get("kind")
    if field == "rarity":
        return card.get("rarity")
    if field == "weight":
        return card.get("weight", 0)
    return None


def _cmp(a, op, b) -> bool:
    if op == "<=":
        return a <= b
    if op == ">=":
        return a >= b
    if op == "<":
        return a < b
    if op == ">":
        return a > b
    if op == "==":
        return a == b
    if op == "!=":
        return a != b
    if op == "in":
        return a in (b if isinstance(b, (list, tuple)) else [b])
    return False


def _card_match(card: dict, flt: dict) -> bool:
    """卡（还在卡组里）是否满足条件，如 {"field":"cost","op":"==","value":1}"""
    if not flt:
        return True
    v = _field(None, card, flt.get("field", "cost"))
    if v is None:
        return False
    return _cmp(v, flt.get("op", "=="), flt.get("value", 0))


_CARD_FIELD_CN = {"cost": "花费", "op_cost": "行动花费", "kind": "种类",
                  "unit_type": "单位类型", "rarity": "稀有度", "weight": "权重"}


def describe_card_filter(flt: dict) -> str:
    """把卡过滤条件说成中文（用于日志与卡面）"""
    if not flt:
        return ""
    f = _CARD_FIELD_CN.get(flt.get("field"), flt.get("field"))
    op = {"==": "为", "!=": "不为", "<=": "不大于", ">=": "不小于",
          "<": "小于", ">": "大于"}.get(flt.get("op"), flt.get("op"))
    v = flt.get("value")
    if flt.get("field") == "unit_type":
        v = R.UNIT_TYPES.get(v, {}).get("name", v)
    if flt.get("field") == "kind":
        v = R.KIND_NAME.get(v, v)
    return f"{f}{op}{v}"


# ------------------------------------------------------------------ 候选集
def _candidates(b, ctx, scope):
    """返回 [(unit|None, card)]"""
    pid = ctx["pid"]
    if scope in ("self",):
        u = ctx.get("source")
        return [(u, u.card)] if u is not None else []
    if scope == "deployed":
        # 「刚刚部署的那个友方单位」（ally_deploy 触发器专用）
        u = ctx.get("deployed")
        return [(u, u.card)] if u is not None else []
    if scope in ("developed", "drawn"):
        # 「刚开发 / 刚抽到的牌」（仍在手牌里，用 (None, card) 表示）
        key = "last_developed" if scope == "developed" else "last_drawn"
        return [(None, c) for c in (ctx.get(key) or [])]
    if scope in ("allies", "ally"):
        return [(u, u.card) for u in b.units_of(pid)]
    if scope in ("enemies", "enemy"):
        return [(u, u.card) for u in b.units_of(1 - pid)]
    if scope in ("any", "all_units", "all"):
        return [(u, u.card) for u in b.units_of(pid) + b.units_of(1 - pid)]
    if scope == "ally_hand":
        return [(None, c) for c in b.players[pid].hand]
    if scope == "enemy_hand":
        return [(None, c) for c in b.players[1 - pid].hand]
    if scope == "ally_deck":
        return [(None, c) for c in b.players[pid].deck]
    return []


def _count_of(b, ctx, scope: str) -> int:
    """某个范围内的牌数（手牌 / 卡组）"""
    return len(_candidates(b, ctx, scope))


def check_cond(b, ctx, cond: dict) -> bool:
    if not cond:
        return True
    # 「若其具有全场最高攻击力」：上一步票向的目标里，每个单位的攻击力
    # 都不低于场上（双方）所有单位的最高攻击力（并列也算最高）
    if cond.get("is_max_atk_on_field"):
        ts = [u for u in (ctx.get("last_targets") or [])
              if u is not None and getattr(u, "alive", False)]
        if not ts:
            return False
        atks = [u.eff_atk for p in (0, 1) for u in b.units_of(p)
                if not u.is_hq and u.alive]
        if not atks:
            return False
        mx = max(atks)
        return all(u.eff_atk >= mx for u in ts)
    # 「若刚抽到的牌是某类」（卡兰巴托：抽到战斗机则 +2/+2）
    if cond.get("drawn_card_field"):
        cf = cond["drawn_card_field"]
        val = cond.get("value")
        for c in (ctx.get("last_drawn") or []):
            v = c.get(cf)
            hit = v == val if isinstance(val, str) else _cmp(
                v or 0, cond.get("op", "=="), int(val or 0))
            if hit:
                return True
        return False
    # 「若弃掉的牌是具有山地的单位」（影2团一类）
    if cond.get("discarded_mountain_unit"):
        for c in (ctx.get("last_discarded") or []):
            if c.get("kind") == R.KIND_UNIT and \
                    R.KW_MOUNTAIN in (c.get("keywords") or []):
                return True
        return False
    # 玩家状态条件：{"player_field":"kredits","op":">=","value":3}（剩余指挥点数）
    if cond.get("player_field"):
        pf = cond["player_field"]
        side = 1 - ctx["pid"] if cond.get("side") == "enemy" else ctx["pid"]
        val = {"kredits": b.players[side].kredits,
               "kredit_max": b.players[side].kredit_max,
               "hand": len(b.players[side].hand),
               "deck": len(b.players[side].deck)}.get(pf)
        if val is None:
            return False
        return _cmp(val, cond.get("op", ">="), int(cond.get("value", 0)))
    # 场上单位数：{"unit_count": True, "line": "front", "owner": "any",
    #              "op": "==", "value": 0} —— 「若前线没有单位」一类
    if cond.get("unit_count"):
        ln = cond.get("line", "front")
        who = cond.get("owner", "any")
        cnt = 0
        for u in b.units_of(0) + b.units_of(1):
            if u.is_hq or not u.alive:
                continue
            if who == "ally" and u.owner != ctx["pid"]:
                continue
            if who == "enemy" and u.owner == ctx["pid"]:
                continue
            if ln and not _in_line(b, ctx["pid"], u, ln):
                continue
            cnt += 1
        return _cmp(cnt, cond.get("op", "=="), int(cond.get("value", 0)))
    # 双方牌数比较：{"count_scope": "ally_hand", "against": "enemy_hand", "op": "<="}
    #   用于「若我方手牌数不大于敌方」这类条件；不带 against 时与常数 value 比。
    if cond.get("count_scope"):
        mine = _count_of(b, ctx, cond["count_scope"])
        if cond.get("against"):
            other = _count_of(b, ctx, cond["against"])
            return _cmp(mine, cond.get("op", "<="), other)
        return _cmp(mine, cond.get("op", "<="), int(cond.get("value", 0)))
    scope = cond.get("scope", "allies")
    field = cond.get("field", "atk")
    op = cond.get("op", "<=")
    value = cond.get("value", 0)
    cands = _candidates(b, ctx, scope)
    hits = 0
    for u, c in cands:
        v = _field(u, c, field)
        if v is None:
            continue
        if _cmp(v, op, value):
            hits += 1
    if cond.get("all"):
        return len(cands) > 0 and hits == len(cands)
    need = cond.get("min", 1)
    return hits >= need


def _in_line(b, pid: int, u, ln: str) -> bool:
    """判断单位是否在指定阵线：front=前线 / support=我方支援线 / enemy_support=敌方支援线"""
    from .battle import LINE_FRONT, HOME_LINE
    if ln == "front":
        return u.line == LINE_FRONT
    if ln == "support":
        return u.line == HOME_LINE[pid]
    if ln == "enemy_support":
        return u.line == HOME_LINE[1 - pid]
    if ln == "any_support":
        return u.line in (HOME_LINE[0], HOME_LINE[1])
    return True


# ------------------------------------------------------------------ 目标选择
def auto_choose(cands):
    """
    没人点选时的默认指向（AI、非交互结算、计划外的额外指向）：
    挑「当前最能打」的那一个，同分按 uid 稳定排序，保证可复现。
    """
    return max(cands, key=lambda u: (u.atk + u.hp, u.uid))


class _HandProxy:
    """手牌卡的轻量代理：让「抉择：复制一张手牌或单位」能走同一套 uid 指向。

    只有 uid / name / is_hand / card 四个属性，不进战场、不算单位。
    """
    def __init__(self, card, index):
        self.uid = 100000 + index
        self.name = card.get("name", "?")
        self.is_hand = True
        self.card = card
        self.alive = True


def _target_candidates(b, ctx, sel, record: bool = False):
    """目标候选集：只做筛选，不决定随机 / 指向（直接指向由玩家点选）"""
    if isinstance(sel, dict) and sel.get("of") == "choice_hand_or_unit":
        out = [u for u in b.units_of(ctx["pid"]) + b.units_of(1 - ctx["pid"])
               if u is not None and u.alive]
        out += [_HandProxy(c, i) for i, c in enumerate(b.players[ctx["pid"]].hand)]
        return out
    if sel is None:
        u = ctx.get("source")
        return [u] if u is not None else []
    if isinstance(sel, str):
        sel = {"of": sel}
    if sel.get("of") == "moved":
        # 「刚刚移动到前线的那个单位」（move_front 触发器专用）
        m = ctx.get("moved")
        return [m] if m is not None and m.alive else []
    if sel.get("of") == "summoned":
        # 「刚刚召集进场的那些单位」（第33空降连「召集一张本单位复制并将其抑制」一类）
        got = ctx.get("last_summoned") or []
        return [u for u in got if u is not None and getattr(u, "alive", False)]
    if sel.get("of") == "attack_target":
        # 「本次攻击被打的那个单位」（本单位攻击时脚本专用；打总部时为总部）
        t = ctx.get("attack_target")
        return [t] if t is not None and not t.is_hq and t.alive else []
    if sel.get("of") == "last_targets":
        # 「上一步票向票选的那批目标」（如单刀直入：压制后若最高攻则消灭）
        return [u for u in (ctx.get("last_targets") or [])
                if u is not None and getattr(u, "alive", False)]
    if sel.get("of") == "adjacent_last_destroyed":
        # 「刚刚被消灭的那个单位的相邻单位」（逐楼抵抗一类）
        info = ctx.get("last_destroyed")
        if not info:
            return []
        out = []
        for s in (info["slot"] - 1, info["slot"] + 1):
            if 0 <= s < R.LINE_CAPACITY:
                u = b.lines[info["line"]][s]
                if u is not None and u.alive and not u.is_hq:
                    out.append(u)
        return out
    of = sel.get("of", "self")
    scope = {"self": "self", "allies": "allies", "ally": "allies",
             "enemies": "enemies", "enemy": "enemies",
             "any": "any", "all": "any",
             "deployed": "deployed"}.get(of, "self")
    cands = [u for u, _ in _candidates(b, ctx, scope) if u is not None]
    if sel.get("exclude_source") and ctx.get("source") is not None:
        cands = [u for u in cands if u is not ctx["source"]]
    # 「无法被敌方指令指向」：指令发起的效果不能选中它（单位攻击不受影响）
    if ctx.get("is_order"):
        cands = [u for u in cands
                 if not (getattr(u, "untargetable_by_orders", False)
                         and u.owner != ctx["pid"])
                 and not (u.has(R.KW_IMMUNE) and u.owner != ctx["pid"])]
        if record:
            # 记下真正被指令选中的敌方单位，供「被敌方指令指向时」触发
            seen = ctx.setdefault("order_targeted", [])
            for u in cands:
                if u.owner != ctx["pid"]:
                    seen.append(u.uid)
    # 「免疫」：敌方任何效果（含指令）都不能指向它；己方效果不受影响
    cands = [u for u in cands
             if not (u.owner != ctx["pid"] and u.has(R.KW_IMMUNE))]
    ln = sel.get("line")
    if ln:
        cands = [u for u in cands if _in_line(b, ctx["pid"], u, ln)]
    # 兵种分类：「消灭所有陆军 / 空军」
    cat = sel.get("category")
    if cat:
        cands = [u for u in cands
                 if R.category_of(getattr(u, "unit_type", None)
                                  or u.card.get("unit_type")) == cat]
    # 关键词筛选：「抑制所有具有守护的单位」（含光环授予的守护）
    kw = sel.get("keyword")
    if kw:
        cands = [u for u in cands if u.has(kw)]
    # 受伤单位（当前防御力低于上限）
    if sel.get("damaged"):
        cands = [u for u in cands if u.hp < u.max_hp]
    flt = sel.get("filter")
    if flt:
        cands = [u for u in cands if check_cond(
            b, {"pid": ctx["pid"], "source": u}, {**flt, "scope": "self"})]
    return cands


def _split_damage(b, ctx, pid, total, out, include_hq=True):
    """把 total 点伤害拆成 1 点 1 点，每 1 点都从全部敌方目标
    （敌方单位 + 敌方总部）里独立随机挑一个打。damage_split 与
    deck_snipe 的随机分配模式共用。"""
    # 目标池：敌方单位（沿用指令指向的豁免规则）+ 敌方总部
    pool_t = list(_target_candidates(b, ctx, {"of": "enemies", "pick": "all"}))
    if include_hq:
        hq = b.players[1 - pid].hq
        if hq is not None and hq.alive:
            pool_t.append(hq)
    if not pool_t:
        out.append("没有敌方目标，伤害落空")
        return
    dealt, wasted = 0, 0
    for _ in range(total):
        alive = [t for t in pool_t if t.alive]
        if not alive:
            wasted = total - dealt
            break
        t = ctx["rng"].choice(alive)
        b._apply_damage(t, 1)
        dealt += 1
    b._cleanup()
    tail = f"（剩余 {wasted} 点无目标可打）" if wasted else ""
    out.append(f"共 {total} 点伤害随机分配至敌方目标，全部命中 {dealt} 点{tail}")


def resolve_targets(b, ctx, sel):
    """解析目标并记账：最近一次解析出的目标列表存在 ctx["last_targets"]，
    供后续步骤用 {"of":"last_targets"} 回指（如单刀直入的两步逻辑）"""
    ts = _resolve_targets(b, ctx, sel)
    if ctx is not None:
        ctx["last_targets"] = list(ts)
    return ts


def _resolve_targets(b, ctx, sel):
    if sel is None:
        u = ctx.get("source")
        return [u] if u is not None else []
    if isinstance(sel, str):
        sel = {"of": sel}
    # 这两个是「语境指向」（刚刚移动的 / 刚死那位的邻居），候选即全部，不过抽取
    if sel.get("of") in ("moved", "adjacent_last_destroyed"):
        return _target_candidates(b, ctx, sel, record=True)
    cands = _target_candidates(b, ctx, sel, record=True)
    if not cands:
        return []
    pick = sel.get("pick", "random")
    if pick == "all":
        return cands
    if pick == "strongest":
        return [max(cands, key=lambda u: u.atk + u.hp)]
    if pick == "weakest":
        return [min(cands, key=lambda u: u.atk + u.hp)]
    if pick == "first":
        return [cands[0]]
    if pick == "choose":
        # 指向：优先取玩家点选的结果（chosen_q 由 Battle 按点选顺序塞入）
        q = ctx.get("chosen_q")
        if q:
            u = q.popleft()
            if u is not None and u in cands:
                return [u]
        return [auto_choose(cands)]
    return [ctx["rng"].choice(cands)]


def plan_choose(b, ctx, steps, depth=0):
    """
    预演一遍步骤，把「需要玩家指向」的地方按结算顺序列出来：
        [{"prompt": "指向一个受伤单位", "cands": [Unit, ...], "op": "destroy"}, ...]
    只有玩家点了目标之后才会真正执行这些步骤，所以不会出现「先结算一半再等选」。
    """
    asks = []
    if not steps or depth > MAX_CHAIN:
        return asks
    for st in steps:
        op = st.get("op")
        if op == "if":
            branch = st.get("then") if check_cond(b, ctx, st.get("cond")) else st.get("else")
            asks += plan_choose(b, ctx, branch, depth + 1)
            continue
        tgt = st.get("target")
        if isinstance(tgt, dict) and tgt.get("pick") == "choose":
            cands = _target_candidates(b, ctx, tgt)
            asks.append({"prompt": f"指向{describe_target(tgt)}",
                         "cands": cands, "op": op})
        if st.get("on_kill"):
            asks += plan_choose(b, ctx, st["on_kill"], depth + 1)
    return asks


# ------------------------------------------------------------------ 执行
def run_steps(b, ctx, steps, depth=0):
    """执行一串步骤，返回可读的结果描述列表"""
    out = []
    if not steps or depth > MAX_CHAIN:
        return out
    pid = ctx["pid"]
    p, foe = b.players[pid], b.players[1 - pid]

    for st in steps:
        op = st.get("op")
        if op == "if":
            branch = st.get("then") if check_cond(b, ctx, st.get("cond")) else st.get("else")
            if branch:
                out += run_steps(b, ctx, branch, depth + 1)
            continue

        if op == "draw":
            side = pid if st.get("side", "self") == "self" else 1 - pid
            n = int(st.get("n", 1))
            # 「抽取等同于敌方单位数的卡牌」（以国之名一类）：
            # 抽牌数在结算这一刻按敌方场上单位数确定
            if st.get("n_from") == "enemy_unit_count":
                n = len(b.units_of(1 - pid))
            flt = st.get("filter")
            # filter（如 {"field":"cost","op":"==","value":1}）→ 检索式抽牌
            where = (lambda c: _card_match(c, flt)) if flt else None
            got = b.draw_cards(side, n, chain=depth + 1,
                               of_kind=st.get("of_kind"), where=where)
            # 「抽到的牌」回指：供「若抽到战斗机则…」这类条件分支使用
            if side == pid:
                ctx["last_drawn"] = [c for c in got if c is not None]
            real = sum(1 for x in got if x is not None)
            kind = {"order": "指令", "unit": "单位",
                    "countermeasure": "反制"}.get(st.get("of_kind"), None)
            tail = f"（{kind}）" if kind else ""
            if flt:
                tail += f"（{describe_card_filter(flt)}）"
            if flt and real < n:
                out.append(f"玩家{side} 抽到 {real}/{n} 张符合条件的牌{tail}")
            else:
                out.append(f"玩家{side} 抽 {real} 张牌{tail}")
            continue

        if op == "draw_until":
            # 抽牌直到己方手牌数与某一方持平（「抽数张牌，直到手牌数与敌方相等」）
            who = st.get("compare", "enemy_hand")
            ref = len(b.players[1 - pid].hand) if who == "enemy_hand" else \
                len(b.players[pid].hand)
            n = b.draw_until(pid, ref)
            if n:
                out.append(f"玩家{pid} 抽 {n} 张牌（手牌追平至 {ref}）")
            else:
                out.append(f"玩家{pid} 手牌已不少于目标（{ref}），不抽牌")
            continue

        if op == "fight":
            # 【战斗】= 纯互打：不耗指挥点、不占攻击次数，也不走伏击 / 反击 /
            # 击杀流程，且烟幕单位同样可以被拉入战斗（战斗不受词条影响）
            src = ctx.get("source")
            if src is None or not src.alive:
                continue
            cands = [t for t in resolve_targets(b, ctx, st.get("target"))
                     if t.alive and not t.is_hq]
            if not cands:
                out.append("场上无可交战的敌方单位")
                continue
            tgt = cands[0] if st.get("pick_strongest") else ctx["rng"].choice(cands)
            b.force_combat(src, tgt)
            out.append(f"「{src.name}」立刻与「{tgt.name}」战斗")
            # 击杀后的子效果（如「若将其消灭，完全修复本单位」）
            if st.get("on_kill") and not tgt.alive:
                out += run_steps(b, ctx, st["on_kill"], depth + 1)
            continue

        if op == "summon":
            # 召唤 / 召集：从卡池里取 N 张单位卡，直接放进指定阵线
            #（不经手牌、不耗指挥点、不算部署），可授予关键词。
            # st["card"] 指定卡名（可不带「国家·」前缀）时按名召集，如 UM-海湾。
            n = int(st.get("n", 1))
            country = st.get("country")
            by_name = st.get("card")
            uts = (st.get("unit_types")
                   or ([st["unit_type"]] if st.get("unit_type") else None))
            wcs = (st.get("weight_classes")
                   or ([st["weight_class"]] if st.get("weight_class") else None))
            cands = []
            for c in (b.pool or {}).values():
                if c.get("kind") != R.KIND_UNIT or c.get("derivative"):
                    continue
                if by_name:
                    if c.get("name") != by_name and \
                            not c.get("name", "").endswith("·" + by_name):
                        continue
                else:
                    if country and c.get("country") != country:
                        continue
                    if uts and c.get("unit_type") not in uts:
                        continue
                    if wcs and R.weight_class_of(c.get("cost", 0)) not in wcs:
                        continue
                cands.append(c)
            if not cands:
                out.append("卡池中没有可召唤的卡，效果落空")
                continue
            from .battle import LINE_FRONT, HOME_LINE
            ln = LINE_FRONT if st.get("line") == "front" else HOME_LINE[pid]
            kws = list(st.get("keywords") or [])
            names = []
            summoned = []
            for _ in range(n):
                pick = ctx["rng"].choice(sorted(cands, key=lambda c: c["id"]))
                u = b.summon(pid, pick, ln)
                if u is None and ctx.get("trigger") == "death":
                    # 亡计召集时阵线满：允许顶替「正在死去的本单位」腾出的
                    # 格子（死一个补一个）；本体不在该阵线则照常落空
                    src = ctx.get("source")
                    if src is not None and src.line == ln and src.slot >= 0:
                        b._remove(src)
                        u = b.summon(pid, pick, ln)
                if u is None:
                    out.append("阵线已满，召集落空")
                    break
                summoned.append(u)
                for kw in kws:
                    if kw not in u.keywords:
                        u.keywords.append(kw)
                        # 效果层临时授予的闪击：当回合即可行动（HMS 伊希海峡号一类）。
                        # 单位自带闪击的情况已由 battle.summon 处理，这里只管授予的。
                        if kw == R.KW_BLITZ:
                            u.refresh_turn()
                names.append(u.name)
            # 记录刚召集进场的单位，供后续步骤（如「并将其抑制」）指向
            ctx["last_summoned"] = summoned
            if names:
                tail = f"，并获得{'、'.join(R.KW_NAME.get(k, k) for k in kws)}" if kws else ""
                out.append(f"将 {len(names)} 张「{'、'.join(names)}」加入"
                           f"{'前线' if ln == LINE_FRONT else '支援阵线'}{tail}")
            continue

        if op == "cost_down":
            # 「若在手中，敌方抽牌时，获得 -1 花费」：改写这张手牌本身的花费
            c = ctx.get("card")
            if c is None:
                out.append("不在手牌中，无效果")
                continue
            n = max(0, int(st.get("n", 1)))
            before = int(c.get("cost", 0))
            c["cost"] = max(0, before - n)
            out.append(f"「{c.get('name')}」花费 -{before - c['cost']}（现为 {c['cost']}）")
            continue

        if op == "discard_random":
            side = 1 - pid if st.get("side", "enemy") == "enemy" else pid
            n = int(st.get("n", 1))
            tp = b.players[side]
            dropped = []
            for _ in range(min(n, len(tp.hand))):
                c = ctx["rng"].choice(tp.hand)
                tp.hand.remove(c)
                dropped.append(c)
                tp.to_discard(c)      # 进入公开弃牌堆
                out.append(f"玩家{side} 随机弃掉「{c['name']}」")
            # 记下弃掉的牌，供「若其是具有山地的单位」一类条件回指
            ctx["last_discarded"] = dropped
            continue

        if op in ("buff", "debuff"):
            sign = -1 if op == "debuff" else 1
            da, dh = int(st.get("atk", 0)), int(st.get("hp", 0))
            sg = "-" if sign < 0 else "+"
            for t in resolve_targets(b, ctx, st.get("target")):
                if not t.alive:
                    continue
                t.atk = max(0, t.atk + sign * da)
                t.hp = t.hp + sign * dh
                t.max_hp = max(t.hp, t.max_hp + sign * dh)
                # 增益带来的血量累计（抑制时据此扣回）；减益优先抵扣增益血量
                if sign > 0 and dh > 0:
                    t.hp_buff = getattr(t, "hp_buff", 0) + dh
                if sign < 0 and dh > 0:
                    t.hp_buff = max(0, getattr(t, "hp_buff", 0) - dh)
                if t.hp <= 0:
                    out.append(f"「{t.name}」{sg}{da}/{sg}{dh} 后防御力归零，被消灭")
                    b._destroy(t)
                else:
                    out.append(f"「{t.name}」获得 {sg}{da}/{sg}{dh}（现为 {t.atk}/{t.hp}）")
            b._cleanup()
            continue

        if op == "inhibit":
            # 抑制（KARDS 官方口径）：被抑制的单位失去**所有**关键词和能力，
            # 并重置攻击力和防御力；被抑制单位返回手中后失去抑制状态。
            # 本项目血量细则（用户定过口径）：已损失的血量不回复——当前血量
            # 高于卡面上限时扣掉增益带来的血量，不高于卡面上限时保持当前血量。
            for t in resolve_targets(b, ctx, st.get("target")):
                if t.is_hq or not t.alive:
                    continue
                card = t.card
                base_max = max(1, int(card.get("hp", 1) or 1))
                if t.hp > base_max:
                    new_hp = t.hp - getattr(t, "hp_buff", 0)
                else:
                    new_hp = t.hp
                new_hp = max(1, min(new_hp, base_max))
                t.atk = max(0, int(card.get("atk", 0) or 0))
                t.max_hp = base_max
                t.hp = new_hp
                t.op_cost = int(card.get("op_cost", 0) or 0)
                # 官方：「失去所有关键词」——含卡面自带的守护/烟幕/伏击/
                # 重甲/闪击等全部清空（能力与光环此前已停摆）
                t.keywords = []
                t.params = {}
                t.if_undamaged = None      # 「未受伤加成」也是能力，一并停摆
                t.temp_keywords = []
                t.suppressed = False
                t.no_hq_turn = -1
                t.untargetable_by_orders = False
                t.untargetable_in_support = False
                t.inhibited = True
                t.hp_buff = 0
                t.flags = {}           # 「本单位击杀触发其他友方单位亡计」一类能力也停摆
                out.append(f"「{t.name}」被抑制（失去所有关键词与能力，"
                           f"现为 {t.atk}/{t.hp}）")
            b._cleanup()
            continue

        if op == "damage":
            v = int(st.get("value", 1))
            for t in resolve_targets(b, ctx, st.get("target")):
                b._direct_damage(t, v)
                out.append(f"「{t.name}」受到 {v} 点伤害")
            b._cleanup()
            continue

        if op == "heal":
            v = int(st.get("value", 1))
            for t in resolve_targets(b, ctx, st.get("target")):
                t.hp = min(t.max_hp, t.hp + v)
                out.append(f"「{t.name}」恢复 {v} 点防御力")
            continue

        if op == "destroy":
            for t in resolve_targets(b, ctx, st.get("target")):
                ctx["last_destroyed"] = {"line": t.line, "slot": t.slot,
                                         "owner": t.owner}
                b._destroy(t)
                out.append(f"「{t.name}」被消灭")
            b._cleanup()
            continue

        if op == "suppress":
            # 压制：被压制的单位无法移动 / 攻击，直到其拥有者回合结束
            for t in resolve_targets(b, ctx, st.get("target")):
                if t.is_hq or not t.alive:
                    continue
                t.suppressed = True
                out.append(f"「{t.name}」被压制（无法移动或攻击，"
                           f"直到其拥有者回合结束）")
            continue

        if op == "full_heal":
            for t in resolve_targets(b, ctx, st.get("target")):
                if not t.alive:
                    continue
                t.hp = t.max_hp
                out.append(f"「{t.name}」被完全修复（{t.hp}/{t.max_hp}）")
            continue

        if op == "buff_hq":
            # 总部防御力 +N（同时抬高上限，属于永久获得防御力）
            side = pid if st.get("side", "self") == "self" else 1 - pid
            v = int(st.get("hp", 1))
            hq = b.players[side].hq
            hq.hp += v
            hq.max_hp += v
            out.append(f"玩家{side} 总部获得 +{v} 防御力（当前 {hq.hp}）")
            continue

        if op == "buff_hand":
            # 给手牌/开发出的卡直接加数值（CL台风90「开发一张5代机并使其 +2/+3」）
            da, dh = int(st.get("atk", 0)), int(st.get("hp", 0))
            src = st.get("of", "developed")
            cards = []
            if src == "developed":
                cards = [c for _, c in _candidates(b, ctx, "developed")]
            elif src == "hand":
                cards = list(b.players[pid].hand)
            for c in cards:
                c["atk"] = max(0, int(c.get("atk", 0) or 0) + da)
                c["hp"] = max(0, int(c.get("hp", 0) or 0) + dh)
                out.append(f"手牌中的「{c['name']}」获得 +{da}/+{dh}")
            continue

        if op == "set_atk_to_hp":
            # 使攻击力等于当前防御力（RFA台风）
            for t in resolve_targets(b, ctx, st.get("target")):
                if t.is_hq or not t.alive:
                    continue
                before = t.atk
                t.atk = max(0, t.hp)
                out.append(f"「{t.name}」的攻击力 {before} → {t.atk}（等于防御力）")
            continue

        if op == "op_cost_zero_this_turn":
            # 本回合友方某类单位行动费归零（最光辉的时刻：空军）
            cat = st.get("category")
            n = 0
            for u in b.units_of(pid):
                if cat and R.category_of(u.unit_type) != cat:
                    continue
                if u.uid not in b.temp_op_zero:
                    b.temp_op_zero[u.uid] = u.op_cost
                u.op_cost = 0
                n += 1
            out.append(f"本回合友方{cat or ''}单位的行动花费为 0（{n} 个）")
            continue

        if op == "count_then":
            # 计数触发：第 n 次满足时执行 steps（SPC·飞鸟三次后自毁）
            key = st.get("key", "count")
            src = ctx.get("source")
            if src is None:
                continue
            k = f"count_{key}"
            cnt = int(src.flags.get(k, 0)) + 1
            src.flags[k] = cnt
            need = int(st.get("n", 1))
            if cnt >= need:
                out.append(f"「{src.name}」已触发 {cnt} 次（达到 {need} 次）")
                out += run_steps(b, ctx, st.get("steps") or [], depth + 1)
            else:
                out.append(f"「{src.name}」已触发 {cnt}/{need} 次")
            continue

        if op == "destroy_self":
            src = ctx.get("source")
            if src is not None and src.alive:
                b._destroy(src)
                out.append(f"「{src.name}」被消灭")
            continue

        if op == "op_cost":
            # 行动花费增减（delta 为负即降低行动花费，下限 0）
            d = int(st.get("delta", 0))
            for t in resolve_targets(b, ctx, st.get("target")):
                if t.is_hq or not t.alive:
                    continue
                before = t.op_cost
                t.op_cost = max(0, t.op_cost + d)
                out.append(f"「{t.name}」的行动花费 {before} → {t.op_cost}")
            continue

        if op == "set_stats":
            # 使目标「变为 a/h」：攻击力与防御力（含上限）直接改写为指定值，
            # 可附带 op_cost_delta 调整其行动花费（一次指向，两个效果都落在同一目标上）
            sa, sh = int(st.get("atk", 1)), int(st.get("hp", 1))
            sd = int(st.get("op_cost_delta", 0))
            for t in resolve_targets(b, ctx, st.get("target")):
                if t.is_hq or not t.alive:
                    continue
                t.atk = max(0, sa)
                t.max_hp = max(1, sh)
                t.hp = min(t.hp, t.max_hp)
                # 「变为 a/h」是绝对改写：改写后增益血量清零
                t.hp_buff = 0
                msg = f"「{t.name}」变为 {t.atk}/{t.hp}"
                if sd:
                    before = t.op_cost
                    t.op_cost = max(0, t.op_cost + sd)
                    msg += f"，行动花费 {before} → {t.op_cost}"
                out.append(msg)
            continue

        if op == "damage_split":
            # 「伤害随机分配」：把总值拆成一点一点的，每 1 点伤害都从
            # 全部敌方目标（敌方单位 + 敌方总部）里独立随机挑一个打。
            total = int(st.get("value", 0))
            if st.get("value_from") == "sum_ally_atk":
                total = sum(max(0, u.eff_atk) for u in b.units_of(pid)
                            if u.alive)
            if total <= 0:
                out.append("友方单位攻击力总和为 0，没有伤害可分配")
                continue
            _split_damage(b, ctx, pid, total, out,
                         include_hq=st.get("include_hq", True))
            continue

        if op == "copy_to_deck":
            # 把某个单位（默认：刚被本单位消灭的那个）复制一份加入指定卡组顶
            side = 1 - pid if st.get("side", "enemy") == "enemy" else pid
            src_u = None
            if st.get("of") == "killed":
                src_u = ctx.get("killed")
            elif st.get("target"):
                got = resolve_targets(b, ctx, st.get("target"))
                src_u = got[0] if got else None
            if src_u is None:
                out.append("没有可复制的单位")
            else:
                import copy as _copy
                deck = b.players[side].deck
                clone = _copy.deepcopy(src_u.card)
                clone["effects"] = []
                deck.insert(0, clone)
                out.append(f"「{src_u.name}」的复制被加入玩家{side} 卡组顶")
            continue

        if op == "copy_chosen_to_deck":
            # 抉择复制：玩家点选的目标（可能是 _HandProxy 手牌卡，也可能是场上单位）
            side = pid if st.get("side", "self") == "self" else 1 - pid
            chosen_q = ctx.get("chosen_q")
            tgt = chosen_q.popleft() if chosen_q else None
            if tgt is None:
                out.append("未选中可复制的目标")
            else:
                import copy as _copy
                clone = _copy.deepcopy(tgt.card)
                clone["effects"] = []
                b.players[side].deck.insert(0, clone)
                out.append(f"「{tgt.name}」的复制被加入玩家{side} 卡组顶")
            continue

        if op == "no_hq_attack":
            # 本单位本回合无法攻击敌方总部
            u = ctx.get("source")
            if u is not None:
                u.no_hq_turn = b.turn
                out.append(f"「{u.name}」本回合无法攻击敌方总部")
            continue

        if op == "add_keyword":
            kw = st.get("keyword")
            until_eot = st.get("until") == "end_of_turn"
            for t in resolve_targets(b, ctx, st.get("target")):
                if kw and kw not in t.keywords:
                    t.keywords.append(kw)
                    if st.get("param") is not None:
                        t.params[kw] = st["param"]
                    tail = "（直到回合结束）" if until_eot else ""
                    out.append(f"「{t.name}」获得「{R.KW_NAME.get(kw, kw)}」{tail}")
                    if until_eot:
                        if not hasattr(t, "temp_keywords") or t.temp_keywords is None:
                            t.temp_keywords = []
                        t.temp_keywords.append((kw, b.turn))
                    # 部署流程中才拿到闪击时，立刻补上本回合的行动能力
                    # （「友方空军部署时使其获得闪击」一类）
                    if kw == R.KW_BLITZ and getattr(t, "just_deployed", False):
                        t.refresh_turn()
                        t.just_deployed = True
                        out.append(f"「{t.name}」因获得闪击，部署当回合即可行动")
            continue

        if op == "armor_mod":
            # 增减重甲数值（豹2A5「攻击时获得 -1 重甲」）：受 KARDS 上限 3
            # 约束，减到 0 时移除重甲关键词与参数；不作用于总部。
            v = int(st.get("value", 0))
            for t in resolve_targets(b, ctx, st.get("target")):
                if t.is_hq or not t.alive:
                    continue
                cur = t.armor()
                new = max(0, min(3, cur + v))
                if new == 0:
                    if R.KW_ARMOR in t.keywords:
                        t.keywords.remove(R.KW_ARMOR)
                    t.params.pop(R.KW_ARMOR, None)
                else:
                    if R.KW_ARMOR not in t.keywords:
                        t.keywords.append(R.KW_ARMOR)
                    t.params[R.KW_ARMOR] = new
                out.append(f"「{t.name}」重甲 {cur} → {new}"
                           + ("（已失去重甲）" if new == 0 else ""))
            b._cleanup()
            continue

        if op == "buff_deck":
            # 给己方卡组顶（第一张单位牌）永久加成——牌还在卡组里，抽到即带加成
            da, dh = int(st.get("atk", 0)), int(st.get("hp", 0))
            side = pid if st.get("side", "self") == "self" else 1 - pid
            deck = b.players[side].deck
            hit = None
            for c in deck:
                if c.get("kind") == R.KIND_UNIT:
                    hit = c
                    break
            if hit is None:
                out.append("卡组中已无单位牌，效果落空")
            else:
                hit["atk"] = int(hit.get("atk", 0)) + da
                hit["hp"] = int(hit.get("hp", 0)) + dh
                out.append(f"卡组顶「{hit['name']}」获得 +{da}/{dh}"
                           f"（现为 {hit['atk']}/{hit['hp']}）")
            continue

        if op == "gain_kredits":
            n = int(st.get("n", 1))
            p.kredits += n
            out.append(f"临时获得 {n} 点指挥点")
            continue

        if op == "gain_slot":
            # 指挥点槽扩张（玩家黑话「跳费」，卡面须展开写完整效果）
            side = pid if st.get("side", "self") == "self" else 1 - pid
            n = int(st.get("n", 1))
            tp = b.players[side]
            got = b.player_gain_slot(side, n)
            if got:
                out.append(f"玩家{side} 的指挥点上限永久 +{got}"
                           f"（槽位 {tp.kredit_max}/{R.SLOT_CAP}，当前指挥点 {tp.kredits}）")
            else:
                out.append(f"玩家{side} 指挥点槽已达上限 12，无效果")
            continue

        if op == "destroy_slot":
            # 敌方指挥点槽破坏（玩家黑话「炸槽」，卡面须展开写完整效果）
            side = 1 - pid if st.get("side", "enemy") == "enemy" else pid
            n = int(st.get("n", 1))
            tp = b.players[side]
            lost = tp.destroy_slot(n)
            if lost:
                out.append(f"玩家{side} 的指挥点上限永久 -{lost}"
                           f"（槽位 {tp.kredit_max}，当前指挥点 {tp.kredits}）")
            else:
                out.append(f"玩家{side} 已无可摧毁的指挥点槽")
            continue

        if op == "damage_hq":
            side = 1 - pid if st.get("side", "enemy") == "enemy" else pid
            # 「敌方回合中，友方总部具有免疫」（加里宁格勒第9师一类）
            if b.hq_immune(side):
                out.append(f"玩家{side} 总部在敌方回合具有免疫，伤害被抵消")
                continue
            v = int(st.get("value", 1))
            b.players[side].hq.hp -= v
            out.append(f"玩家{side} 总部受到 {v} 点伤害（剩余 {b.players[side].hq.hp}）")
            b._check_win()
            continue

        if op == "heal_hq":
            side = pid if st.get("side", "self") == "self" else 1 - pid
            v = int(st.get("value", 1))
            hq = b.players[side].hq
            hq.hp = min(hq.max_hp + 30, hq.hp + v)
            out.append(f"玩家{side} 总部恢复 {v} 点防御力（当前 {hq.hp}）")
            continue

        if op == "grant":
            where = st.get("where", "deck_top_unit")
            grant = {"trigger": st.get("trigger", "draw"), "steps": st.get("steps", [])}
            deck = p.deck
            idx = -1
            if where == "deck_top_unit":
                idx = next((i for i, c in enumerate(deck) if c.get("kind") == "unit"), -1)
            elif where == "deck_top":
                idx = 0 if deck else -1
            if idx < 0 or idx >= len(deck):
                out.append("卡组中没有可授予目标的单位")
                continue
            card = deck[idx]
            card["effects"] = list(card.get("effects", [])) + [grant]
            out.append(f"卡组顶的「{card['name']}」获得「{grant['trigger']}」效果")
            continue

        if op == "return_hand":
            returned = []
            for t in resolve_targets(b, ctx, st.get("target")):
                card = t.card
                b.players[t.owner].hand.append(card)
                b._remove(t)
                returned.append(card)
                out.append(f"「{t.name}」返回其所有者手牌")
            ctx["last_returned"] = returned
            continue

        if op == "hand_op_cost":
            # 修改刚撤退/刚加入手牌的卡的行动费（电子实验战斗机「撤退且行动费 +5」）
            cards = ctx.get("last_returned") or []
            if not cards and st.get("of") == "hand":
                cards = list(b.players[pid].hand[-1:])
            for c in cards:
                before = int(c.get("op_cost", 0) or 0)
                after = int(st.get("value", before))
                c["op_cost"] = after
                out.append(f"手牌中的「{c['name']}」行动花费 {before} → {after}")
            continue

        if op == "develop":
            # 开发：从卡池里随机一张符合（国家 / 单位类型 / 吨位）的卡加入手牌。
            # 开发出来的牌不进卡组，也与抽牌无关。
            country = st.get("country")
            uts = (st.get("unit_types")
                   or ([st["unit_type"]] if st.get("unit_type") else None))
            wcs = (st.get("weight_classes")
                   or ([st["weight_class"]] if st.get("weight_class") else None))
            cands = []
            for c in (b.pool or {}).values():
                if c.get("kind") != R.KIND_UNIT or c.get("derivative"):
                    continue
                if country and c.get("country") != country:
                    continue
                if uts and c.get("unit_type") not in uts:
                    continue
                if wcs and R.weight_class_of(c.get("cost", 0)) not in wcs:
                    continue
                tags = st.get("tags")
                if tags and not any(t in (c.get("tags") or []) for t in tags):
                    continue
                cands.append(c)
            if not cands:
                out.append("卡池中没有可开发的卡，效果落空")
                continue
            pick = ctx["rng"].choice(sorted(cands, key=lambda c: c["id"]))
            import copy as _copy
            if len(b.players[pid].hand) >= R.HAND_LIMIT:
                b.players[pid].to_discard(_copy.deepcopy(pick))
                out.append(f"手牌已满，开发出的「{pick['name']}」被弃掉")
            else:
                clone = _copy.deepcopy(pick)
                b.players[pid].hand.append(clone)
                ctx["last_developed"] = [clone]
                out.append(f"开发并获得「{pick['name']}」")
            continue

        if op == "add_card":
            # 把一张衍生卡（抽不到、带不了）加入手牌
            key = st.get("card") or st.get("name")
            card = DERIVATIVE_CARDS.get(key)
            if card is None:
                out.append(f"（未定义的衍生卡：{key}）")
            elif len(b.players[pid].hand) >= R.HAND_LIMIT:
                out.append(f"手牌已满，「{card['name']}」无法加入手牌")
            else:
                import copy as _copy
                b.players[pid].hand.append(_copy.deepcopy(card))
                out.append(f"将「{card['name']}」加入手牌")
            continue

        if op == "hq_grant":
            # 使总部获得一项持久能力（本局持续，如「友方坦克部署时 +1/+1」）
            side = pid if st.get("side", "self") == "self" else 1 - pid
            grant = {"trigger": st.get("trigger", "ally_deploy"),
                     "steps": st.get("steps", []),
                     "desc": st.get("desc", "总部能力")}
            b.hq_grants.setdefault(side, []).append(grant)
            out.append(f"玩家{side} 总部获得「{grant['desc']}」")
            continue

        if op == "end_turn_now":
            # 暴风雨前的宁静一类：效果结算完立刻结束本回合
            #（由 Battle.deploy 在指令结算完后统一兑现）
            b._force_end_turn = True
            out.append("立即结束本回合")
            continue

        if op == "deck_snipe":
            # 「移除卡组顶的 XX」一类：从卡组顶往下找第一张符合条件
            # （国家 / 兵种类别 / 单位类型）的单位卡并移除之；
            # 卡组里没有符合条件的牌则不移除、无伤害。
            deck = p.deck
            fc = st.get("country")
            cat = st.get("category")
            fts = st.get("unit_types") or []
            hit = None
            for c in deck:
                if c.get("kind") != R.KIND_UNIT:
                    continue
                if fc and c.get("country") != fc:
                    continue
                if fts and c.get("unit_type") not in fts:
                    continue
                if cat and R.category_of(c.get("unit_type")) != cat:
                    continue
                hit = c
                break
            if hit is None:
                out.append("卡组里没有符合条件的牌，效果落空")
                continue
            deck.remove(hit)
            dmg = max(0, int(hit.get("atk", 0) or 0))
            out.append(f"移除卡组顶的「{hit['name']}」（攻击力 {dmg}）")
            if st.get("damage") == "split":
                # 等同其攻击力的伤害，随机分配至所有敌方目标（单位 + 总部）
                if dmg <= 0:
                    out.append("其攻击力为 0，没有伤害可分配")
                else:
                    _split_damage(b, ctx, pid, dmg, out, include_hq=True)
            else:
                foe_hq = b.players[1 - pid].hq
                if b.hq_immune(1 - pid):
                    out.append("敌方总部在敌方回合具有免疫，伤害被抵消")
                else:
                    foe_hq.hp -= dmg
                    out.append(f"对敌方总部造成 {dmg} 点伤害（剩余 {foe_hq.hp}）")
                    b._check_win()
            continue

        if op == "delay":
            # 梅福券一类：效果延迟到下个友方回合开始时（恢复指挥点之后）结算
            sub = st.get("steps") or []
            b.delayed.append({"side": pid, "steps": [dict(x) for x in sub]})
            out.append("效果将于下个友方回合开始时生效")
            continue

        if op == "listen_this_turn":
            # 拼死一搏一类：本回合内挂一个临时监听器，
            # 满足 trigger（如 enemy_destroy）时执行 steps；回合结束时清空
            b.round_listeners.append({
                "pid": pid,
                "trigger": st.get("trigger", "enemy_destroy"),
                "steps": [dict(x) for x in (st.get("steps") or [])],
                "turn": b.turn,
            })
            out.append(f"本回合内：敌方单位被消灭时，触发一次后续效果")
            continue

        if op == "unit_flag":
            # 波斯走廊一类：给目标单位打上能力标记（不是关键词，不进徽标行）
            flg = st.get("flag")
            for t in resolve_targets(b, ctx, st.get("target")):
                if t.is_hq or not t.alive:
                    continue
                t.flags[flg] = True
                out.append(f"「{t.name}」获得能力「{st.get('desc', flg)}」")
            continue

        out.append(f"（未实现的效果 {op}）")
    return out


def fire(b, pid: int, trigger: str, source=None, rng: random.Random = None,
         extra: dict = None) -> list:
    """触发一个单位/玩家的事件脚本，返回描述列表"""
    # 被抑制的单位：效果脚本全部停摆
    if source is not None and getattr(source, "inhibited", False):
        return []
    ctx = {"pid": pid, "source": source, "rng": rng or b.rng,
           "trigger": trigger}
    if extra:
        ctx.update(extra)
    if source is not None:
        scripts = list(source.card.get("effects", []))
    else:
        scripts = []
    out = []
    for i, sc in enumerate(scripts):
        if sc.get("trigger") != trigger:
            continue
        # 「一回合一次」：同一条脚本每回合只触发一次
        if sc.get("once_per_turn") and source is not None:
            key = (trigger, i)
            if source.used_once.get(key) == b.turn:
                continue
            source.used_once[key] = b.turn
        res = run_steps(b, ctx, sc.get("steps", []), 0)
        for r in res:
            b.note(f"[{trigger}] {r}")
        out += res
    return out


def fire_all(b, pid: int, trigger: str, rng: random.Random = None,
             require=None, extra: dict = None) -> list:
    """
    触发己方「所有单位」的同类事件脚本（用于回合开始、获得指挥点槽等全场触发）。
    require: 可选谓词，用于额外筛选（如「本单位在前线时」）
    extra:   附加进 ctx 的字段（如 move_front 的 moved = 刚移动的单位）
    """
    out = []
    for u in list(b.units_of(pid)):
        if not u.alive or u.is_hq:
            continue
        if require and not require(u):
            continue
        res = fire(b, pid, trigger, source=u, rng=rng, extra=extra)
        out += res
    return out


def fire_hq_grants(b, pid: int, trigger: str, extra: dict = None,
                   rng: random.Random = None) -> list:
    """
    总部获得的持久能力（「使友方总部获得『友方坦克部署时使其 +1/+1』」一类）。
    与单位脚本分开存放于 Battle.hq_grants[pid]，source 固定为该方总部。
    """
    grants = getattr(b, "hq_grants", {}).get(pid) or []
    if not grants:
        return []
    hq = b.players[pid].hq
    ctx = {"pid": pid, "source": hq, "rng": rng or b.rng}
    if extra:
        ctx.update(extra)
    out = []
    for sc in list(grants):
        if sc.get("trigger") != trigger:
            continue
        out += run_steps(b, ctx, sc.get("steps", []), 0)
    return out


def hq_floor_of(b, pid: int, source=None) -> int:
    """己方总部防御力下限：场上存在带 hq_floor 光环/标志的单位且满足条件时生效（默认 0 = 无保护）"""
    floor = 0
    for u in b.units_of(pid):
        if not u.alive or u.is_hq:
            continue
        aura = u.card.get("aura") or {}
        fl = aura.get("hq_floor")
        if not fl:
            continue
        cond = aura.get("hq_floor_when")
        if cond and not _unit_cond(u, cond):
            continue
        floor = max(floor, int(fl))
    return floor


def _unit_cond(u, cond: dict) -> bool:
    """对单位自身做简单条件判断（如 line == front）"""
    from .battle import LINE_FRONT
    if cond.get("line") == "front":
        return u.line == LINE_FRONT
    if cond.get("line") == "support":
        return u.line != LINE_FRONT
    if "atk" in cond:
        return _cmp(u.atk, cond.get("op", ">="), cond["atk"])
    return True


def fire_card(b, pid: int, card: dict, trigger: str, chain: int = 0, rng=None) -> list:
    """触发一张手牌/卡组中的卡的事件脚本（source 为空；card 指向这张牌本身，
    供「若在手中，……时获得 -1 花费」一类改自身数据的脚本使用）"""
    ctx = {"pid": pid, "source": None, "card": card, "rng": rng or b.rng}
    out = []
    for sc in card.get("effects", []):
        if sc.get("trigger") != trigger:
            continue
        res = run_steps(b, ctx, sc.get("steps", []), chain)
        for r in res:
            b.note(f"[{trigger}] {r}")
        out += res
    return out


# ------------------------------------------------------------------ 描述文本
_FIELD_CN = {"atk": "攻击力", "hp": "防御力", "cost": "花费", "op_cost": "行动花费",
             "unit_type": "单位类型", "kind": "种类", "rarity": "稀有度", "max_hp": "防御力"}
_OP_CN = {"<=": "不大于", ">=": "不小于", "==": "等于", "!=": "不等于", "<": "小于", ">": "大于", "in": "属于"}
_SCOPE_CN = {"self": "本单位", "allies": "友方单位", "enemies": "敌方单位", "any": "任意单位",
             "all_units": "任意单位", "ally_hand": "我方手牌", "enemy_hand": "敌方手牌",
             "deployed": "该单位"}
_OF_CN = {"self": "本单位", "allies": "随机友方单位", "enemies": "随机敌方单位", "any": "随机单位", "all": "随机单位",
          "moved": "该单位", "adjacent_last_destroyed": "其相邻单位"}


# ------------------------------------------------------------------ 光环（持续效果）
def _unit_field(u, field):
    """光环条件一律取**基础值**，避免「攻击力≥4」这类条件被自身加成抬高而无限递归"""
    if field == "atk":
        return u.atk
    if field == "hp":
        return u.hp
    if field == "max_hp":
        return u.max_hp
    if field == "unit_type":
        return u.unit_type
    if field == "cost":
        return u.card.get("cost", 0)
    if field == "op_cost":
        return u.op_cost
    return None


def aura_applies(source, target, aura: dict) -> bool:
    """光环 source 是否作用于 target"""
    scope = aura.get("scope", "allies")
    same_side = source.owner == target.owner
    if scope in ("allies", "ally") and not same_side:
        return False
    if scope in ("enemies", "enemy") and same_side:
        return False
    flt = aura.get("filter")
    if flt:
        v = _unit_field(target, flt.get("field", "atk"))
        if v is None or not _cmp(v, flt.get("op", ">="), flt.get("value", 0)):
            return False
    return True


def aura_of_unit(b, unit) -> dict:
    """
    汇总所有作用于 unit 的光环，返回
    {"atk": int, "hp": int, "keywords": [...], "damage_bonus": int}
    光环写在卡片的 `aura` 字段（dict 或 list[dict]），只有持牌单位活着在场时才生效。
    """
    out = {"atk": 0, "hp": 0, "keywords": [], "damage_bonus": 0}
    if unit.is_hq or not unit.alive:
        return out
    # 被抑制的单位：既不发出光环，也不接受光环
    if getattr(unit, "inhibited", False):
        return out

    for u in b.units_of(0) + b.units_of(1):
        if getattr(u, "inhibited", False):
            continue
        raw = u.card.get("aura")
        if not raw or not u.alive:
            continue
        for a in (raw if isinstance(raw, list) else [raw]):
            if aura_applies(u, unit, a):
                out["atk"] += int(a.get("atk", 0))
                out["hp"] += int(a.get("hp", 0))
                out["damage_bonus"] += int(a.get("damage_bonus", 0))
                for k in a.get("keywords", []):
                    if k not in out["keywords"]:
                        out["keywords"].append(k)
    return out


_AURA_SCOPE_CN = {"allies": "友方", "ally": "友方", "enemies": "敌方", "enemy": "敌方", "any": "双方"}


def describe_aura(raw) -> str:
    """光环文本的中文描述"""
    from . import rules as R
    out = []
    for a in (raw if isinstance(raw, list) else [raw]):
        who = _AURA_SCOPE_CN.get(a.get("scope", "allies"), "双方")
        tgt = "单位"
        flt = a.get("filter")
        if flt:
            f = flt.get("field", "atk")
            v = flt.get("value")
            if f == "unit_type":
                names = [R.unit_type_name(x) or x for x in
                         (v if isinstance(v, list) else [v])]
                tgt = "、".join(names)
            elif f == "atk":
                tgt = f"攻击力{_OP_CN.get(flt.get('op', '>='), '')}{v}的单位"
        # 纯伤害加成的光环不该带「具有」
        if (a.get("damage_bonus") and not a.get("atk") and not a.get("hp")
                and not a.get("keywords")):
            out.append(f"{who}{tgt}造成的伤害 +{a['damage_bonus']}")
            continue
        # 总部防御下限（枪骑兵一类）
        if a.get("hq_floor"):
            when = a.get("hq_floor_when") or {}
            cond = "本单位在前线时，" if when.get("line") == "front" else ""
            out.append(f"{cond}友方总部防御力无法降至 {a['hq_floor']} 以下")
            continue
        parts = []
        # 攻击力/防御力加成放最前，读起来像"具有 +1 攻击力与闪击"
        if a.get("atk"):
            parts.append(f"+{a['atk']} 攻击力")
        if a.get("hp"):
            parts.append(f"+{a['hp']} 防御力")
        words = [f"「{R.KW_NAME.get(k, k)}」" for k in a.get("keywords", [])]
        if a.get("damage_bonus"):
            words.append(f"造成的伤害 +{a['damage_bonus']}")
        if parts and words:
            body = "，".join(parts) + "与" + "、".join(words)
        else:
            body = "、".join(words) or "，".join(parts)
        out.append(f"{who}{tgt}具有{body}")
    return "；".join(out)


def describe_damage_mul(raw: dict) -> str:
    """单位自带的伤害倍率文案（如「对总部和陆军造成的伤害翻倍」）"""
    mul = int(raw.get("mul", 1))
    vs = raw.get("vs") or ["any"]
    n = {2: "翻倍", 3: "变为三倍", 4: "变为四倍"}.get(mul, f"×{mul}")
    if "any" in vs:
        return f"本单位造成的伤害{n}"
    parts = []
    if "hq" in vs:
        parts.append("总部")
    if "ground" in vs:
        parts.append("陆军")
    if "air" in vs:
        parts.append("空军")
    if not parts:
        return f"本单位造成的伤害{n}"
    return f"对{'和'.join(parts)}造成的伤害{n}"


def describe_cond(cond: dict, short: bool = False) -> str:
    # 「若其具有全场最高攻击力」（并列也算）
    if cond.get("is_max_atk_on_field"):
        return "若其具有全场最高攻击力"
    # 「若弃掉的牌是具有山地的单位」
    if cond.get("discarded_mountain_unit"):
        return "若弃掉的牌是具有山地的单位"
    # 场上单位数（「若前线没有单位」）
    if cond.get("unit_count"):
        ln = {"front": "前线", "support": "我方支援阵线",
              "enemy_support": "敌方支援阵线", "any_support": "支援阵线"}.get(
                  cond.get("line", "front"), "")
        who = {"ally": "我方", "enemy": "敌方"}.get(cond.get("owner", "any"), "")
        o = _OP_CN.get(cond.get("op", "=="), cond.get("op", ""))
        v = cond.get("value", 0)
        head = "若" if not short else ""
        tail = "没有单位" if (v == 0 and cond.get("op", "==") == "==") \
            else f"{o}{v} 个单位"
        return f"{head}{ln}{who}{tail}"
    # 双方牌数比较（「若我方手牌数不大于敌方」）
    if cond.get("count_scope"):
        mine = _SCOPE_CN.get(cond["count_scope"], cond["count_scope"])
        o = _OP_CN.get(cond.get("op", "<="), cond.get("op", ""))
        if cond.get("against"):
            other = _SCOPE_CN.get(cond["against"], cond["against"])
            mine = mine.replace("我方", "我方").replace("你", "你")
            if short:
                return f"我方{mine}{o}{other}"
            self_s = mine.replace("我方", "").replace("你", "").strip()
            return f"若我方{self_s}{o}{other}".replace("我方我方", "我方")
        if short:
            return f"{mine}{o}{cond.get('value', 0)}"
        return f"若{mine}{o}{cond.get('value', 0)}"
    f = _FIELD_CN.get(cond.get("field", "atk"), cond.get("field", ""))
    o = _OP_CN.get(cond.get("op", "<="), cond.get("op", ""))
    v = cond.get("value")
    if cond.get("field") == "unit_type":
        from . import rules as R
        if isinstance(v, (list, tuple)):      # op="in"：值是一组类型
            v = "、".join(R.unit_type_name(x) or str(x) for x in v)
        else:
            v = R.unit_type_name(v) or v
    if short:                       # 用作目标筛选修饰语
        return f"{f}{o}{v}"
    s = _SCOPE_CN.get(cond.get("scope", "allies"), "友方单位")
    head = f"若{s}中有" if not cond.get("all") else f"若{s}全部"
    if cond.get("min", 1) > 1:
        head += f"至少 {cond['min']} 个"
    return f"{head}{f}{o}{v}"


def describe_target(sel) -> str:
    if sel is None:
        return "本单位"
    if isinstance(sel, str):
        return _OF_CN.get(sel, sel)
    if sel.get("of") == "moved":
        return "该单位"
    base = _OF_CN.get(sel.get("of", "self"), "本单位")
    if sel.get("pick") == "all":
        base = base.replace("随机", "所有")
    flt = sel.get("filter")
    if flt and flt.get("field") == "unit_type":
        # 「所有步兵、坦克」比「所有单位（单位类型属于步兵、坦克）」自然得多
        v = flt.get("value")
        names = "、".join(R.unit_type_name(x) or str(x)
                         for x in (v if isinstance(v, list) else [v]))
        base = (base.replace("所有单位", f"所有{names}").replace("随机单位", f"随机{names}")
                if base in ("所有单位", "随机单位") else f"{base}中的{names}")
    elif flt:
        base += f"（{describe_cond(flt, short=True)}）"
    ln = sel.get("line")
    if ln:
        base += {"front": "（位于前线）", "support": "（位于我方支援阵线）",
                 "enemy_support": "（位于敌方支援阵线）",
                 "any_support": "（位于支援阵线）"}.get(ln, "")
    cat = sel.get("category")
    if cat:
        cn = R.CATEGORY_NAME.get(cat, cat)
        base = (base.replace("所有单位", f"所有{cn}").replace("随机单位", f"随机{cn}")
                if base in ("所有单位", "随机单位") else f"{base}中的{cn}")
    kw = sel.get("keyword")
    if kw:
        kn = R.KW_NAME.get(kw, kw)
        base = (base.replace("所有单位", f"所有具有「{kn}」的单位")
                    .replace("随机单位", f"随机具有「{kn}」的单位")
                if base in ("所有单位", "随机单位") else f"{base}中具有「{kn}」的")
    if sel.get("damaged"):
        base = (base.replace("所有单位", "所有受伤单位")
                    .replace("随机单位", "随机受伤单位"))
        if "受伤" not in base:
            base += "（受过伤）"
    if sel.get("exclude_source"):
        base += "（不含本单位）"
    if sel.get("pick") == "choose":
        # 指向：卡面不写「随机」，因为是玩家自己挑
        base = base.replace("随机", "一个")
    return base


def describe_step(st: dict) -> str:
    op = st.get("op")
    if op == "draw":
        who = "你" if st.get("side", "self") == "self" else "敌方"
        kind = {"order": "指令", "unit": "单位",
                "countermeasure": "反制"}.get(st.get("of_kind"), None)
        tail = f"张{kind}" if kind else "张牌"
        if st.get("filter"):
            tail = f"张{kind or '牌'}（{describe_card_filter(st['filter'])}）"
        if st.get("n_from") == "enemy_unit_count":
            return f"{who}抽取等同于敌方单位数的卡牌"
        return f"{who}抽 {st.get('n', 1)} {tail}"
    if op == "draw_until":
        who = "敌方" if st.get("compare", "enemy_hand") == "enemy_hand" else "己方"
        return f"抽数张牌，直到你的手牌数与{who}相等"
    if op == "fight":
        s = f"立刻与{describe_target(st.get('target'))}战斗"
        if st.get("on_kill"):
            s += "，若将其消灭，" + "，".join(describe_step(x) for x in st["on_kill"])
        return s
    if op == "develop":
        uts = st.get("unit_types") or ([st["unit_type"]] if st.get("unit_type") else [])
        wcs = (st.get("weight_classes")
               or ([st["weight_class"]] if st.get("weight_class") else []))
        tn = "或".join(R.unit_type_name(x) for x in uts) or "单位"
        wn = "/".join(R.weight_class_name(x) for x in wcs)
        return f"开发一张{wn}{tn}"
    if op == "add_card":
        return f"将一张「{st.get('card') or st.get('name')}」加入手牌"
    if op == "hq_grant":
        return f"使友方总部获得「{st.get('desc', '总部能力')}」"
    if op == "discard_random":
        who = "敌方" if st.get("side", "enemy") == "enemy" else "你"
        return f"{who}随机弃 {st.get('n', 1)} 张牌"
    if op == "buff":
        a, h = st.get("atk", 0), st.get("hp", 0)
        if a and h:
            return f"{describe_target(st.get('target'))}获得 +{a}/+{h}"
        if a:
            return f"{describe_target(st.get('target'))}获得 +{a} 攻击力"
        return f"{describe_target(st.get('target'))}获得 +{h} 防御力"
    if op == "debuff":
        a, h = st.get("atk", 0), st.get("hp", 0)
        if a and h:
            return f"{describe_target(st.get('target'))}获得 -{a}/-{h}"
        if a:
            return f"{describe_target(st.get('target'))}获得 -{a} 攻击力"
        return f"{describe_target(st.get('target'))}获得 -{h} 防御力"
    if op == "cost_down":
        return f"本单位花费 -{st.get('n', 1)}"
    if op == "damage":
        return f"对{describe_target(st.get('target'))}造成 {st.get('value', 1)} 点伤害"
    if op == "heal":
        return f"{describe_target(st.get('target'))}恢复 {st.get('value', 1)} 点防御力"
    if op == "destroy":
        return f"消灭{describe_target(st.get('target'))}"
    if op == "suppress":
        return f"压制{describe_target(st.get('target'))}（无法移动或攻击，直到其拥有者回合结束）"
    if op == "inhibit":
        return (f"抑制{describe_target(st.get('target'))}"
                f"（失去所有关键词与能力，数值回卡面；已损失的血量不回复）")
    if op == "full_heal":
        return f"完全修复{describe_target(st.get('target'))}"
    if op == "buff_hq":
        return f"{'我方' if st.get('side', 'self') == 'self' else '敌方'}总部获得 +{st.get('hp', 1)} 防御力"
    if op == "op_cost":
        d = int(st.get("delta", 0))
        tail = f"降低 {abs(d)} 点行动花费" if d < 0 else f"提高 {d} 点行动花费"
        return f"{describe_target(st.get('target'))}{tail}"
    if op == "set_stats":
        sa, sh = st.get("atk", 1), st.get("hp", 1)
        s = f"使{describe_target(st.get('target'))}变为 {sa}/{sh}"
        if st.get("op_cost_delta"):
            s += f"，并使其提高 {st['op_cost_delta']} 点行动花费"
        return s
    if op == "damage_split":
        if st.get("value_from") == "sum_ally_atk":
            head = "造成等同于友方单位攻击力总和的伤害"
        else:
            head = f"造成 {st.get('value', 0)} 点伤害"
        return f"{head}，随机分配至所有敌方目标（每 1 点独立选择目标，含敌方总部）"
    if op == "copy_to_deck":
        who = "敌方" if st.get("side", "enemy") == "enemy" else "我方"
        return f"将其复制加入{who}卡组顶"
    if op == "no_hq_attack":
        return "本单位本回合无法攻击敌方总部"
    if op == "add_keyword":
        nm = R.KW_NAME.get(st.get('keyword'), st.get('keyword'))
        tail = "，直到回合结束" if st.get("until") == "end_of_turn" else ""
        return f"{describe_target(st.get('target'))}获得「{nm}」{tail}"
    if op == "armor_mod":
        v = int(st.get("value", 0))
        return f"{describe_target(st.get('target'))}的重甲 {v:+d}"
    if op == "buff_deck":
        who = "我方" if st.get("side", "self") == "self" else "敌方"
        return (f"使{who}卡组顶的单位获得 +{st.get('atk', 0)}/+{st.get('hp', 0)}"
                f"（抽到时已带此加成）")
    if op == "gain_kredits":
        return f"临时获得 {st.get('n', 1)} 点指挥点"
    if op == "gain_slot":
        who = "你" if st.get("side", "self") == "self" else "敌方"
        return f"{who}的指挥点上限永久 +{st.get('n', 1)}（本局有效，最高 12），并立即补满"
    if op == "destroy_slot":
        who = "敌方" if st.get("side", "enemy") == "enemy" else "你"
        return f"{who}的指挥点上限永久 -{st.get('n', 1)}，其当前指挥点一并削减"
    if op == "damage_hq":
        return f"对{'敌方' if st.get('side', 'enemy') == 'enemy' else '我方'}总部造成 {st.get('value', 1)} 点伤害"
    if op == "heal_hq":
        return f"{'我方' if st.get('side', 'self') == 'self' else '敌方'}总部恢复 {st.get('value', 1)} 点防御力"
    if op == "grant":
        w = "卡组顶的单位" if st.get("where", "deck_top_unit") == "deck_top_unit" else "卡组顶的牌"
        inner = "；".join(describe_step(s) for s in st.get("steps", []))
        t = TRIGGER_CN.get(st.get("trigger", "draw"), st.get("trigger", "draw"))
        return f"使{w}获得「{t}：{inner}」"
    if op == "summon":
        if st.get("card"):
            where = "前线" if st.get("line") == "front" else "支援阵线"
            return f"召集 {st.get('n', 1)} 张「{st['card']}」（直接加入我方{where}）"
        uts = st.get("unit_types") or ([st["unit_type"]] if st.get("unit_type") else [])
        wcs = (st.get("weight_classes")
               or ([st["weight_class"]] if st.get("weight_class") else []))
        tn = "或".join(R.unit_type_name(x) for x in uts) or "单位"
        wn = "/".join(R.weight_class_name(x) for x in wcs)
        where = "前线" if st.get("line") == "front" else "支援阵线"
        kws = st.get("keywords") or []
        tail = f"，使其获得{'、'.join(R.KW_NAME.get(k, k) for k in kws)}" if kws else ""
        return f"将 {st.get('n', 1)} 张{wn}{tn}加入{where}{tail}"
    if op == "return_hand":
        return f"使{describe_target(st.get('target'))}返回其所有者手牌"
    if op == "end_turn_now":
        return "立即结束本回合"
    if op == "deck_snipe":
        if st.get("category"):
            tns = R.CATEGORY_NAME.get(st["category"], "单位")
        else:
            tns = "、".join(R.unit_type_name(x) for x in st.get("unit_types") or []) or "单位"
        head = f"移除卡组顶的一张{tns}（从卡组顶往下找到的第一张）"
        if st.get("damage") == "split":
            return f"{head}，造成等同于其攻击力的伤害，随机分配至所有敌方目标"
        return f"{head}，对敌方总部造成等同于其攻击力的伤害"
    if op == "delay":
        inner = "，".join(describe_step(s) for s in st.get("steps", []))
        return f"下个友方回合开始时：{inner}"
    if op == "listen_this_turn":
        inner = "，".join(describe_step(s) for s in st.get("steps", []))
        return f"本回合，敌方单位被消灭时：{inner}"
    if op == "unit_flag":
        return f"使{describe_target(st.get('target'))}获得「{st.get('desc', st.get('flag', '能力'))}」"
    if op == "if":
        then_txt = "，".join(describe_step(s) for s in st.get("then", []))
        else_txt = "，".join(describe_step(s) for s in st.get("else", [])) if st.get("else") else ""
        s = f"{describe_cond(st.get('cond', {}))}，则{then_txt}"
        if else_txt:
            s += f"；否则{else_txt}"
        return s
    return str(op)


# 效果触发词（不是词条）：卡面上「触发词：具体效果」里的前半句。
# 唯一数据源在 rules.ABILITY_TERMS，这里只是取名字用。
TRIGGER_CN = {k: v["name"] for k, v in R.ABILITY_TERMS.items()}


def describe_effects(effects: list) -> str:
    if not effects:
        return ""
    parts = []
    for sc in effects:
        t = TRIGGER_CN.get(sc.get("trigger"), sc.get("trigger"))
        body = "，".join(describe_step(s) for s in sc.get("steps", [])).lstrip("，")
        head = "一回合一次，" if sc.get("once_per_turn") else ""
        parts.append(f"{head}{t}：{body}")
    return "。 ".join(parts) + "。"
