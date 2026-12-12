# -*- coding: utf-8 -*-
"""
2039 v2 战斗引擎（KARDS 式）
=============================
· 三条阵线：己方支援阵线 / 前线 / 敌方支援阵线，每条 5 格（总部占 1 格）
· 总部 20 防，位于支援阵线中央，摧毁总部即获胜
· 指挥点：每回合上限 +1（上限 12）并补满；部署与行动均需付费
· 单位类型 6 种：步兵 / 坦克 / 火炮 / 战斗机 / 轰炸机 / ★直升机
· 反击伤害 = 被攻击方当前攻击力
· 【战斗】是独立术语：纯互打，仅无视双方的【词条】与【单位类型】，
  一切【效果】照常生效（见 Battle.pure_combat 与 rules.FIGHT_TERM）
"""

import random
from collections import deque
from typing import Optional

from . import rules as R
from . import effects as E

MAX_DEATH_CHAIN = 8     # 亡计连锁深度上限

LINE_P0_SUPPORT = 0
LINE_FRONT = 1
LINE_P1_SUPPORT = 2

HOME_LINE = {0: LINE_P0_SUPPORT, 1: LINE_P1_SUPPORT}
ENEMY_LINE = {0: LINE_P1_SUPPORT, 1: LINE_P0_SUPPORT}
DIR = {0: +1, 1: -1}          # 朝敌方前进的方向

# 空军单位（战斗中不受「对陆军伤害加成」影响）
AIR_TYPES = {R.UNIT_FIGHTER, R.UNIT_BOMBER, R.UNIT_HELICOPTER}
# 陆军单位
GROUND_TYPES = {R.UNIT_INFANTRY, R.UNIT_TANK, R.UNIT_ARTILLERY}


def _copy_card(card: dict) -> dict:
    """卡组用卡副本（浅拷贝 + 效果脚本独立列表）"""
    c = dict(card)
    if card.get("effects"):
        c["effects"] = [dict(s) for s in card["effects"]]
    return c


# ================================================================== 单位
class Unit:
    _seq = 0

    def __init__(self, card: dict, owner: int, is_hq: bool = False):
        Unit._seq += 1
        self.uid = Unit._seq
        self.card = card
        self.owner = owner
        self.is_hq = is_hq
        self.battle = None       # 入场时由 Battle 赋值，用于查询光环
        self.name = card["name"]
        self.unit_type = card.get("unit_type")
        self.atk = card.get("atk", 0)
        self.hp = card.get("hp", 20 if is_hq else 1)
        self.max_hp = self.hp
        self.keywords = list(card.get("keywords", []))
        self.params = dict(card.get("params", {}))
        self.op_cost = card.get("op_cost", 0)
        self.line = -1
        self.slot = -1
        # 行动状态
        self.just_deployed = True
        self.moves_left = 0
        self.attacks_left = 0
        self.has_acted_ever = False
        self.ambush_turn = -1
        self.shock_used = False
        self.suppressed = False
        self.alive = True
        self.used_once: dict = {}      # 「一回合一次」脚本的触发记录 {(trigger, idx): turn}
        self.no_hq_turn = -1          # 本回合无法攻击敌方总部（B2-ME 一类）
        # 无法被敌方指令指向（苏利 / 勒克莱尔一类）：不免疫单位攻击，只免疫指令
        self.untargetable_by_orders = bool(card.get("untargetable_by_orders"))
        # 位于支援阵线时无法被攻击（大累·ktl-c2 一类）：只挡单位攻击，移到前线后照常挨打
        self.untargetable_in_support = bool(card.get("untargetable_in_support"))
        # 临时关键词（「直到回合结束」）：[(kw, expire_turn)]
        self.temp_keywords: list = []
        # 未受伤时的自身加成：{"atk": 2, "keywords": [KW_FURY]}（大累·F-35-D-2040 一类）
        self.if_undamaged = card.get("if_undamaged") or None
        # 抑制（扰乱一类）：效果与加成全部移除，效果脚本 / 光环 / 增伤停摆
        self.inhibited = False
        # 增益带来的血量累计（抑制时用于扣回：当前血量 > 卡面上限才扣）
        self.hp_buff = 0
        # 能力标记（非关键词，不进徽标行）：如「本单位击杀后触发其他友方单位亡计」
        self.flags: dict = {}

    # ---------- 查询 ----------
    @property
    def spec(self) -> dict:
        return R.UNIT_TYPES.get(self.unit_type, {})

    @property
    def undamaged(self) -> bool:
        """未受伤 = 当前防御力不低于初始防御力（「若未受伤」一类条件）"""
        return self.hp >= self.max_hp

    def has(self, kw: str) -> bool:
        """关键词 = 自身词条 ∪ 未受伤加成 ∪ 光环授予"""
        if kw in self.keywords:
            return True
        if self.if_undamaged and self.undamaged \
                and kw in (self.if_undamaged.get("keywords") or []):
            return True
        if self.battle is not None and not self.is_hq:
            return kw in self.battle.aura_keywords(self)
        return False

    @property
    def eff_atk(self) -> int:
        """有效攻击力 = 基础攻击力 + 未受伤加成 + 光环加成（被抑制时只算基础攻击力）"""
        base = self.atk
        if self.inhibited:
            return max(0, base)
        if self.if_undamaged and self.undamaged:
            base += int(self.if_undamaged.get("atk", 0) or 0)
        if self.battle is not None and not self.is_hq:
            base += self.battle.aura_atk(self)
        return max(0, base)

    @property
    def aura_kws(self) -> list:
        """仅由光环带来的关键词（用于前端标记）；被抑制时不接受任何光环"""
        if self.inhibited or self.battle is None or self.is_hq:
            return []
        return [k for k in self.battle.aura_keywords(self) if k not in self.keywords]

    def armor(self) -> int:
        return self.params.get(R.KW_ARMOR, 0) if self.has(R.KW_ARMOR) else 0

    @property
    def smokescreen_active(self) -> bool:
        return self.has(R.KW_SMOKE) and not self.has_acted_ever

    def refresh_turn(self):
        spec = self.spec
        self.moves_left = 1
        self.attacks_left = 2 if self.has(R.KW_FURY) else 1
        if spec.get("move_and_attack"):     # 坦克：移动 + 攻击
            self.moves_left = 1
        self.just_deployed = False
        self.suppressed = False

    def can_act_now(self) -> bool:
        if self.just_deployed and not self.has(R.KW_BLITZ):
            return False
        if self.suppressed:
            return False
        return self.moves_left > 0 or self.attacks_left > 0

    def to_dict(self, hide: bool = False) -> dict:
        return {
            "uid": self.uid, "name": self.name, "owner": self.owner,
            "is_hq": self.is_hq, "unit_type": self.unit_type,
            "unit_type_name": "总部" if self.is_hq else R.unit_type_name(self.unit_type or ""),
            "icon": "🏛" if self.is_hq else self.spec.get("icon", ""),
            "atk": self.eff_atk, "base_atk": self.atk,
            "hp": self.hp, "max_hp": self.max_hp,
            "op_cost": self.op_cost, "line": self.line, "slot": self.slot,
            "keywords": self.keywords, "aura_keywords": self.aura_kws,
            "params": self.params,
            "smokescreen": self.smokescreen_active,
            "suppressed": self.suppressed,
            "inhibited": self.inhibited,
            "pierce_armor": bool(self.card.get("pierce_armor")),
            "vs_air_atk": int(self.card.get("vs_air_atk", 0) or 0),
            "can_move": (not self.just_deployed or self.has(R.KW_BLITZ)) and self.moves_left > 0,
            "can_attack": (not self.just_deployed or self.has(R.KW_BLITZ)) and self.attacks_left > 0
                           and not self.suppressed,
            "country": self.card.get("country_name", ""),
            "rarity": self.card.get("rarity", ""),
            "rarity_name": R.rarity_name(self.card.get("rarity", "standard")),
            "text": self.card.get("text", ""),
            "effects_text": E.describe_effects(self.card.get("effects", []) or []),
            "aura_text": E.describe_aura(self.card.get("aura")) if self.card.get("aura") else "",
        }


# ================================================================== 玩家
class PlayerState:
    def __init__(self, pid: int, deck_cards: list, hq_card: dict, seed: int = 0):
        self.pid = pid
        self.rng = random.Random(seed * 977 + pid)
        deck_cards = list(deck_cards)
        self.rng.shuffle(deck_cards)
        self.deck = deck_cards
        self.hand: list = []
        # 弃牌堆：所有离开手牌且不回到战场/卡组的牌都进这里，双方公开可见
        # 指令使用后、单位被消灭、随机弃牌、手牌溢出、开发溢出都记入
        self.discard: list = []
        self.kredits = 0
        self.kredit_max = 0
        self.fatigue = 0
        self.hq = Unit(hq_card, pid, is_hq=True)
        self.counters: list = []      # 已激活的反制 [{card, }]
        self.draw_seq = 0

    # ---------- 指挥点槽（跳费 / 炸槽）----------
    def gain_slot(self, n: int) -> int:
        """跳费：永久增加指挥点槽（并立即补满新增部分）"""
        n = max(0, min(R.RAMP_MAX_PER_CARD, int(n)))
        before = self.kredit_max
        self.kredit_max = min(R.SLOT_CAP, self.kredit_max + n)
        got = self.kredit_max - before
        self.kredits += got
        return got

    def destroy_slot(self, n: int) -> int:
        """炸槽：减少指挥点槽，当前指挥点同步削减"""
        n = max(0, min(R.BREAK_MAX_PER_CARD, int(n)))
        before = self.kredit_max
        self.kredit_max = max(R.SLOT_MIN, self.kredit_max - n)
        lost = before - self.kredit_max
        if self.kredits > self.kredit_max:
            self.kredits = self.kredit_max
        return lost

    # ---------- 弃牌堆（公开可见） ----------
    def to_discard(self, card: dict):
        """把一张牌放入弃牌堆（双方都能看到弃了什么）"""
        if card:
            self.discard.append(card)

    # ---------- 抽牌 ----------
    def draw(self, n: int = 1, of_kind: str = None, where=None) -> list:
        """
        抽牌。of_kind 限定只抽某种牌：翻过不符合的牌会依次放到卡组底，
        全卡组无该种类时不出牌（避免无限翻检）。

        where(card)->bool 时为**检索式**抽牌（「抽 2 张花费为 1 的单位」）：
        从卡组中找出符合的牌直接入手牌，找不到了就停（不触发疲劳）。
        """
        if where is not None:
            drawn = []
            for _ in range(n):
                hit = next((i for i, c in enumerate(self.deck) if where(c)), None)
                if hit is None:
                    break
                c = self.deck.pop(hit)
                if len(self.hand) >= R.HAND_LIMIT:
                    self.to_discard(c)      # 手牌已满，抽到的牌进弃牌堆
                    drawn.append(None)
                    continue
                self.hand.append(c)
                drawn.append(c)
            return drawn
        drawn = []
        for _ in range(n):
            if not self.deck:
                self.fatigue += 1
                drawn.append(None)
                continue
            scanned = 0
            while scanned < len(self.deck):
                if of_kind is None or self.deck[0].get("kind") == of_kind:
                    break
                self.deck.append(self.deck.pop(0))   # 不符合的牌沉底
                scanned += 1
            if self.deck and (of_kind is None
                              or self.deck[0].get("kind") == of_kind):
                c = self.deck.pop(0)
            else:
                self.fatigue += 1
                drawn.append(None)
                continue
            if len(self.hand) >= R.HAND_LIMIT:
                self.to_discard(c)      # 超手牌上限抽到的牌进弃牌堆
                drawn.append(None)
                continue
            self.hand.append(c)
            drawn.append(c)
        return drawn


# ================================================================== 战斗
class Battle:
    def __init__(self, deck0: dict, deck1: dict, pool: dict,
                 seed: int = None, first: int = 0):
        self.pool = pool
        self.seed = seed if seed is not None else random.randint(1, 10 ** 6)
        self.rng = random.Random(self.seed)
        from . import deck as D
        # 卡组中的卡使用副本，效果脚本（如“授予卡组顶单位抽取效果”）不会污染卡池
        cards0 = [_copy_card(pool[c]) for c in deck0["cards"] if c in pool]
        cards1 = [_copy_card(pool[c]) for c in deck1["cards"] if c in pool]
        self.players = [
            PlayerState(0, cards0, pool[deck0["hq"]], self.seed + 1),
            PlayerState(1, cards1, pool[deck1["hq"]], self.seed + 2),
        ]
        self.lines: list = [[None] * R.LINE_CAPACITY for _ in range(3)]
        # 总部放入支援阵线中央
        for p in (0, 1):
            u = self.players[p].hq
            self._place(u, HOME_LINE[p], 2)
        self.current: int = first
        self.turn: int = 0
        self.winner: Optional[int] = None
        self.log: list = []
        self.first_draw_done = False
        self._death_depth = 0
        # 卡组耗尽后的疲劳伤害无视总部防御下限保护（否则可能出现永久僵局）
        self.hq_unprotected: set = set()
        # 总部获得的持久能力（「使友方总部获得『友方坦克部署时使其 +1/+1』」一类）
        self.hq_grants: dict = {0: [], 1: []}
        # 【指向】等待玩家点选目标的效果（部署 / 指令打出后挂起，点完才结算）
        self.pending: Optional[dict] = None
        # 延迟效果（梅福券一类「下个友方回合开始时生效」）：[{side, steps}]
        self.delayed: list = []
        # 指令要求立即结束回合（暴风雨前的宁静一类），结算完后由 deploy 兑现
        self._force_end_turn = False
        # 本回合临时监听器（拼死一搏「本回合敌方单位被消灭时抽一张牌」一类）：
        # [{pid, trigger, steps, turn}]，回合结束时清空
        self.round_listeners: list = []
        # 本回合临时行动费归零（「最光辉的时刻」）：{uid: 原行动费}，回合结束还原
        self.temp_op_zero: dict = {}
        # 是否由真人操作：只有真人需要弹「指向」，AI 一律自动挑目标
        self.interactive = False

    # ---------------------------------------------------------------- 光环
    def aura_of(self, u: Unit) -> dict:
        """某单位的当前光环加成 {atk, hp, keywords, damage_bonus}"""
        return E.aura_of_unit(self, u)

    def aura_atk(self, u: Unit) -> int:
        return self.aura_of(u)["atk"]

    def aura_keywords(self, u: Unit) -> list:
        return self.aura_of(u)["keywords"]

    def aura_dmg_bonus(self, u: Unit) -> int:
        return self.aura_of(u)["damage_bonus"]

    def dmg_mul(self, attacker: Unit, target: Unit) -> int:
        """
        攻击者的伤害倍率（如 V-3 阵风「对总部和陆军造成的伤害翻倍」）。
        卡字段 damage_mul: {"mul": 2, "vs": ["hq", "ground"]}
        vs 取值：hq=总部 / ground=陆军（步兵坦克火炮） / air=空军 / any=全部
        """
        cfg = attacker.card.get("damage_mul")
        if not cfg or attacker.inhibited:
            return 1
        vs = cfg.get("vs") or ["any"]
        if "any" in vs:
            return int(cfg.get("mul", 1))
        if target.is_hq:
            return int(cfg.get("mul", 1)) if "hq" in vs else 1
        if target.unit_type in AIR_TYPES:
            return int(cfg.get("mul", 1)) if "air" in vs else 1
        return int(cfg.get("mul", 1)) if "ground" in vs else 1

    # ---------------------------------------------------------------- 基础
    def _place(self, u: Unit, line: int, slot: int):
        u.battle = self          # 入场后即可享受 / 提供光环
        u.line, u.slot = line, slot
        self.lines[line][slot] = u

    def _remove(self, u: Unit):
        if self.lines[u.line][u.slot] is u:
            self.lines[u.line][u.slot] = None
        u.alive = False
        u.line, u.slot = -1, -1

    def units_of(self, pid: int) -> list:
        out = []
        for line in self.lines:
            for u in line:
                if u and u.owner == pid and not u.is_hq:
                    out.append(u)
        return out

    def frontline_controller(self) -> Optional[int]:
        for u in self.lines[LINE_FRONT]:
            if u:
                return u.owner
        return None

    def enemy_of(self, pid: int) -> int:
        return 1 - pid

    def note(self, text: str):
        self.log.append({"turn": self.turn, "text": text})
        if len(self.log) > 400:
            self.log = self.log[-400:]

    # ---------------------------------------------------------------- 效果
    # ------------------------------------------------------------ 战斗（术语）
    def _fight_damage(self, attacker: Unit, target: Unit) -> int:
        """
        【战斗】中一方造成的伤害 = 当前攻击力 + 光环伤害加成，再乘卡面伤害倍率。
        效果照常参与（与「效果」无关的部分才算豁免）；重甲是【词条】，不减伤。
        """
        amount = attacker.eff_atk
        bonus = self.aura_dmg_bonus(attacker)
        if bonus:
            amount += bonus
        mul = self.dmg_mul(attacker, target)
        if mul != 1:
            amount *= mul
        return max(0, amount)

    def pure_combat(self, a: Unit, d: Unit) -> None:
        """
        【战斗】的正式定义 —— 纯互打（仅豁免词条与单位类型）。

          · 不受双方任何【词条】影响：伏击不先手、冲击照吃反击、烟幕可被拉入
            战斗、重甲不减伤、动员不减身材、守护 / 奋战 / 闪击一律不参与；
          · 不受双方任何【单位类型】影响：无视邻线限制、无视火炮 / 轰炸机 /
            直升机的反击免疫、无视战斗机对轰炸机的拦截，一律互打互吃；
          · 【效果】照常生效：光环伤害加成、卡面伤害倍率（damage_mul）、
            「部署 / 亡计 / 攻击时 / 消灭后」这类效果触发词全部照常触发；
            亡计不是词条，所以战斗中被消灭也照常结算亡计；
          · 同时结算：先各自扣血再统一判定死亡，不存在「先被打死就打不出手」；
          · 基础数值 = 双方当前面板攻击力（含已生效的 +X/-X 修正）。
        """
        if not a.alive or not d.alive or a.is_hq or d.is_hq:
            return
        da, dd = self._fight_damage(a, d), self._fight_damage(d, a)
        self.note(f"[战斗] 「{a.name}」({da}/{a.hp}) ⚔ 「{d.name}」({dd}/{d.hp})"
                  f"　纯互打：无视词条与单位类型，效果照常")
        # 攻击时脚本（效果照常）
        if self._has_script(a.card, "attack"):
            for r in E.fire(self, a.owner, "attack", source=a):
                self.note(f"[攻击时] {r}")
        if not a.alive or not d.alive:
            self._cleanup()
            self._check_win()
            return
        # 同时结算
        a.hp -= dd
        d.hp -= da
        self.note(f"　双方互相造成 {da} / {dd} 点伤害")
        # 消灭后脚本（效果照常）
        if d.hp <= 0 and a.alive and self._has_script(a.card, "attack_kill"):
            for r in E.fire(self, a.owner, "attack_kill", source=a,
                            extra={"killed": d}):
                self.note(f"[击杀] {r}")
        for u in (a, d):
            if u.hp <= 0 and u.alive:
                self.note(f"「{u.name}」在战斗中被消灭")
                # 亡计是【效果】（触发词），不是词条 → 战斗中照常触发
                self._destroy(u)
        self._cleanup()
        self._check_win()

    def force_combat(self, a: Unit, d: Unit, charge: bool = False) -> None:
        """
        卡面「与一个敌方单位战斗」专用：不消耗指挥点、不占用本回合攻击次数，
        结算走【战斗】定义（纯互打），不再过伏击 / 冲击 / 反击免疫流程。
        """
        if not a.alive or not d.alive:
            return
        self.note(f"[效果] 「{a.name}」立刻与「{d.name}」战斗")
        self.pure_combat(a, d)

    def draw_cards(self, pid: int, n: int = 1, chain: int = 0,
                   of_kind: str = None, where=None) -> list:
        """抽牌并触发「抽取」效果；of_kind 限定抽出指定种类的牌（如只抽指令）；
        where(card)->bool 为检索式抽牌（如「抽 2 张花费为 1 的单位」）"""
        p = self.players[pid]
        drawn = p.draw(n, of_kind=of_kind, where=where)
        if chain <= E.MAX_CHAIN:
            for c in drawn:
                if c is None:
                    continue
                E.fire_card(self, pid, c, "draw", chain=chain)
        # 对手手牌里的「敌方抽牌时」监听（如「若在手中，敌方抽牌时获得 -1 花费」）
        # 一张一张算：一次抽 2 张 = 两次「抽牌时」
        if chain <= E.MAX_CHAIN:
            for _ in range(sum(1 for c in drawn if c is not None)):
                self._fire_enemy_draw_watch(pid, chain)
        return drawn

    def _fire_enemy_draw_watch(self, drawer: int, chain: int = 0) -> None:
        """某方抽牌后，通知对手手牌中带 enemy_draw 脚本的卡"""
        watcher = self.enemy_of(drawer)
        for c in list(self.players[watcher].hand):
            if self._has_script(c, "enemy_draw"):
                E.fire_card(self, watcher, c, "enemy_draw", chain=chain + 1)

    def draw_until(self, pid: int, target_n: int, cap: int = 12) -> int:
        """
        一直抽牌直到手牌数达到 target_n（不会超过值堆叠上限 cap 次迭代）。
        卡组抽空或已达到目标即停止，返回实际抽到的张数。
        """
        p, total = self.players[pid], 0
        while len(p.hand) < target_n and total < cap:
            got = self.draw_cards(pid, 1, chain=0)
            if not got or got[0] is None:
                break
            total += 1
        return total

    def _has_script(self, card: dict, trigger: str) -> bool:
        return any(s.get("trigger") == trigger for s in card.get("effects", []) or [])

    # ---------------------------------------------------------------- 回合
    def start_game(self):
        self.draw_cards(0, R.START_HAND_FIRST)
        self.draw_cards(1, R.START_HAND_SECOND)
        self.note(f"先手：玩家0（4 张）；后手：玩家1（5 张）")
        self.begin_turn(first=True)

    def begin_turn(self, first: bool = False):
        self.turn += 1
        # 「直到回合结束」的临时关键词到期（turn 已 +1，上一回合获得的一律失效）
        for u in self.units_of(0) + self.units_of(1):
            if u.temp_keywords:
                for kw, exp in u.temp_keywords:
                    if exp < self.turn:
                        if kw in u.keywords:
                            u.keywords.remove(kw)
                        self.note(f"「{u.name}」失去临时关键词「{R.KW_NAME.get(kw, kw)}」")
                u.temp_keywords = [x for x in u.temp_keywords if x[1] >= self.turn]
        p = self.players[self.current]
        # 「回合开始时」＝ 回合开始的一瞬间：
        # 早于恢复指挥点、早于反制到期、早于动员、早于抽牌，是本回合最先发生的事。
        # 触发者为「即将开始这个回合的玩家」。
        self.note(f"— 第 {self.turn} 回合：玩家{self.current} 回合开始")
        E.fire_all(self, self.current, "turn_start")
        E.fire_hq_grants(self, self.current, "turn_start")
        self._check_win()
        if self.winner is not None:
            return
        # 恢复指挥点
        p.kredit_max = min(R.KREDIT_CAP, p.kredit_max + 1)
        p.kredits = p.kredit_max
        # 延迟效果（梅福券一类「下个友方回合开始时生效」）：
        # 在恢复指挥点之后结算，临时指挥点不会被覆盖掉
        if self.delayed:
            due = [d for d in self.delayed if d["side"] == self.current]
            self.delayed = [d for d in self.delayed if d["side"] != self.current]
            for d in due:
                ctx = {"pid": self.current, "source": None, "rng": self.rng,
                       "trigger": "turn_start"}
                for r in E.run_steps(self, ctx, d["steps"]):
                    self.note(f"[延迟生效] {r}")
                self._check_win()
                if self.winner is not None:
                    return
        # 到期的反制失效
        p.counters = [c for c in p.counters if c.get("turns", 0) > 0]
        for c in p.counters:
            c["turns"] -= 1
        p.counters = [c for c in p.counters if c["turns"] > 0]
        # 单位行动刷新 + 动员
        for u in self.units_of(self.current):
            u.refresh_turn()
            if u.has(R.KW_MOBILIZE):
                u.atk += 1
                u.hp += 1
                u.max_hp += 1
        # 抽牌（先手第一回合不抽）
        if not (first and self.current == 0):
            drawn = self.draw_cards(self.current, 1)
            if drawn and drawn[0] is None:
                p.hq.hp -= p.fatigue
                self.hq_unprotected.add(self.current)
                self.note(f"玩家{self.current} 卡组已空，总部受到 {p.fatigue} 点疲劳伤害"
                          f"（疲劳伤害无视总部保护）")
        self.note(f"  玩家{self.current} 指挥点 {p.kredits}/{p.kredit_max}")
        self._check_win()

    def end_turn(self):
        if self.winner is not None:
            return
        if self.pending:
            # 还有效果等着指向：先点完目标再结束回合
            return
        # 「回合结束时」＝ 点击「结束回合」按钮后的一瞬间：
        # 晚于本回合的所有操作，早于交给对手、早于对手回合的任何动作
        # （含对手恢复指挥点、动员、抽牌）。触发者为「刚刚结束这个回合的玩家」。
        self.note(f"— 玩家{self.current} 回合结束")
        E.fire_all(self, self.current, "turn_end")
        E.fire_hq_grants(self, self.current, "turn_end")
        self._check_win()
        if self.winner is not None:
            return
        # 压制状态在拥有者回合结束时解除（延迟一回合）
        for u in self.units_of(self.current):
            if u.suppressed:
                u.suppressed = False
        # 本回合临时监听器（拼死一搏一类）到期：只清掉属于刚结束回合玩家的那批
        self.round_listeners = [ls for ls in self.round_listeners
                                if ls.get("pid") != self.current]
        # 「最光辉的时刻」行动费归零还原
        for u in self.units_of(self.current) + self.units_of(self.enemy_of(self.current)):
            if u.uid in self.temp_op_zero:
                u.op_cost = self.temp_op_zero.pop(u.uid)
        self.current = self.enemy_of(self.current)
        self.begin_turn()

    # ---------------------------------------------------------------- 部署
    def hand_cost_bonus(self, pid: int, card: dict) -> int:
        """
        手牌花费光环：我方场上单位给手牌里的卡追加的花费
        （如「友方非伊希维亚卡获得 +2 花费」）。同一张卡可被多个单位叠加。
        """
        bonus = 0
        for u in self.units_of(pid):
            a = u.card.get("hand_cost_aura")
            if not a:
                continue
            if a.get("exclude_own_country") and \
                    card.get("country") == u.card.get("country"):
                continue          # 本国卡不受影响
            if a.get("only_kinds") and card.get("kind") not in a["only_kinds"]:
                continue
            if a.get("only_tags") and not any(
                    t in (card.get("tags") or []) for t in a["only_tags"]):
                continue
            if a.get("only_country") and card.get("country") != a["only_country"]:
                continue
            bonus += int(a.get("cost", 0))
        return bonus

    def eff_cost(self, pid: int, card: dict) -> int:
        """这张卡对 pid 而言的实际花费（含手牌花费光环）"""
        return max(0, int(card.get("cost", 0)) + self.hand_cost_bonus(pid, card))

    def can_deploy(self, pid: int, hand_index: int) -> tuple:
        p = self.players[pid]
        if self.current != pid:
            return False, "不是你的回合"
        if not (0 <= hand_index < len(p.hand)):
            return False, "手牌序号不存在"
        card = p.hand[hand_index]
        cost = self.eff_cost(pid, card)
        if cost > p.kredits:
            return False, f"指挥点不足（需要 {cost}，剩余 {p.kredits}）"
        if card["kind"] in (R.KIND_UNIT,):
            if self._free_slots(HOME_LINE[pid]) == 0:
                return False, "支援阵线已满"
        return True, ""

    def _free_slots(self, line: int) -> int:
        return sum(1 for s in self.lines[line] if s is None)

    def _mountain_bonus(self, u: "Unit"):
        """
        「山地」词条：本单位部署或加入战场时，
        友方场上每有一个其他（未被抑制的）山地单位，本单位获得 +1/+1。
        首个山地单位没有队友，不获得加成。
        """
        if not u.has(R.KW_MOUNTAIN) or u.inhibited:
            return
        n = sum(1 for x in self.units_of(u.owner)
                if x is not u and not x.is_hq and x.alive
                and not x.inhibited and x.has(R.KW_MOUNTAIN))
        if n > 0:
            u.atk += n
            u.hp += n
            u.max_hp += n
            u.hp_buff = getattr(u, "hp_buff", 0) + n
            self.note(f"[山地] 「{u.name}」获得 +{n}/+{n}（友方场上其他山地单位 {n} 个）")

    def _entry_blitz(self, u: "Unit", is_deploy: bool = False):
        """
        「闪击」词条入场判定：入场当回合即可移动 / 攻击。
        deploy 保留「刚部署」标记（供部署类判定用）；召唤 / 召集则不加该标记。
        """
        if u.has(R.KW_BLITZ):
            u.refresh_turn()
            if is_deploy:
                u.just_deployed = True
            self.note(f"「{u.name}」闪击：入场当回合即可行动")

    def _apply_entry_keywords(self, u: "Unit", is_deploy: bool = False):
        """
        单位入场词条的【统一判定入口】。
        任何单位进入战场——玩家部署、亡计召集、效果召唤/加入阵线——
        都必须经过这里，确保「闪击当回合可行动」「山地按友方山地数加成」
        等入场词条在任何路径下都一致生效，不再依赖各调用点是否记得判定。

        其余词条（守护 / 重甲 / 伏击 / 烟幕 / 奋战 / 动员 / 冲击 / 免疫）
        均为被动或回合触发，靠 has() 动态判定或初始状态已就位，无需入场处理。
        """
        self._entry_blitz(u, is_deploy=is_deploy)
        self._mountain_bonus(u)

    def summon(self, pid: int, card: dict, line: int = None) -> "Unit":
        """
        把一张卡直接放进战场（不经手牌、不耗指挥点、不算部署）。
        用于「将 N 张 XX 加入阵线」一类效果。阵线满时返回 None。
        """
        ln = HOME_LINE[pid] if line is None else line
        # 前线同一时间只能由一方控制：敌方占着前线时不能召唤进前线
        if ln == LINE_FRONT:
            ctrl = self.frontline_controller()
            if ctrl is not None and ctrl != pid:
                self.note("[召唤] 敌方控制着前线，无法加入前线")
                return None
        slot = next((i for i, s in enumerate(self.lines[ln]) if s is None), -1)
        if slot < 0:
            return None
        import copy as _copy
        u = Unit(_copy.deepcopy(card), pid)
        self._place(u, ln, slot)
        self.note(f"[召唤] 「{u.name}」加入{'前线' if ln == LINE_FRONT else '支援阵线'} {slot + 1} 号位")
        # 统一入场词条判定（闪击 / 山地）——部署、召集、召唤一律走这里
        self._apply_entry_keywords(u, is_deploy=False)
        # 「友方单位部署或加入时」——加入（不经手牌、不算部署）单独用 ally_add 触发，
        # 与 ally_deploy 分开，避免把「部署时」的效果误触发。限深 3 层防脚本互相召唤。
        depth = getattr(self, "_add_depth", 0)
        if depth < 3:
            self._add_depth = depth + 1
            try:
                res = E.fire_all(self, pid, "ally_add", extra={"deployed": u},
                                 require=lambda s: s is not u)
                if res:
                    self.note(f"[友方单位加入] {'；'.join(res)}")
            finally:
                self._add_depth = depth
        return u

    def player_gain_slot(self, pid: int, n: int) -> int:
        """扩张指挥点槽（会触发「友方额外获得指挥点槽时」一类效果）"""
        got = self.players[pid].gain_slot(n)
        if got:
            E.fire_all(self, pid, "slot_gain")
        return got

    def hq_floor(self, pid: int) -> int:
        """该玩家总部防御力下限（枪骑兵一类「总部防御无法降至 1 以下」）"""
        return E.hq_floor_of(self, pid)

    def hq_immune(self, pid: int) -> bool:
        """
        「敌方回合中，友方总部具有免疫」（加里宁格勒第9师一类）：
        场上有该玩家存活且未被抑制的单位带 hq_immune_enemy_turn 标记，
        且现在不是该玩家的回合（＝敌方回合中）时，其总部免疫一切伤害。
        """
        if self.current == pid:
            return False
        for u in self.units_of(pid):
            if u.alive and not u.inhibited and u.card.get("hq_immune_enemy_turn"):
                return True
        return False

    # ---------------------------------------------------------------- 指向
    def _interactive_for(self, pid: int) -> bool:
        """只有真人（玩家0）需要弹「指向」；AI / 测试一律自动挑目标"""
        return bool(self.interactive) and pid == 0 and pid == self.current

    def _ask(self, asks, kind, pid, card, unit=None, steps=None, choice=None) -> str:
        self.pending = {"kind": kind, "pid": pid, "card": card, "unit": unit,
                        "steps": steps, "choice": choice,
                        "asks": asks, "answers": [], "i": 0}
        return asks[0]["prompt"]

    def _deploy_scripts(self, card: dict) -> list:
        return [e for e in (card.get("effects") or []) if e.get("trigger") == "deploy"]

    def _after_deploy(self, pid: int, u: "Unit"):
        # 全场「友方单位部署时」脚本（deployed = 刚部署的单位；不含刚上场的自己）
        res = E.fire_all(self, pid, "ally_deploy", extra={"deployed": u},
                         require=lambda s: s is not u)
        if res:
            self.note(f"[友方单位部署] {'；'.join(res)}")
        # 总部获得的持久能力（竞争战法 / 云天之王 一类）
        res = E.fire_hq_grants(self, pid, "ally_deploy", extra={"deployed": u})
        if res:
            self.note(f"[总部能力] {'；'.join(res)}")
        self._cleanup()
        self._check_win()

    def choose_target(self, uid: int = None) -> tuple:
        """玩家点了「指向」的目标（uid 必须在本轮高亮的候选里）"""
        p = self.pending
        if not p:
            return False, "当前没有等待指向的效果"
        ask = p["asks"][p["i"]]
        u = None
        if ask["cands"]:
            u = next((x for x in ask["cands"] if x.uid == uid), None)
            if u is None:
                return False, f"只能指向高亮的目标：{ask['prompt']}"
        p["answers"].append(u)
        p["i"] += 1
        # 还有下一处指向 → 继续问
        while p["i"] < len(p["asks"]) and not p["asks"][p["i"]]["cands"]:
            p["answers"].append(None)
            p["i"] += 1
        if p["i"] < len(p["asks"]):
            nxt = p["asks"][p["i"]]
            self.note(f"继续{nxt['prompt']}")
            return True, nxt["prompt"]
        return self._finish_pending()

    def _finish_pending(self) -> tuple:
        p, self.pending = self.pending, None
        chosen = deque(x for x in p["answers"] if x is not None)
        pid, card = p["pid"], p["card"]
        if p["kind"] == "deploy":
            u = p["unit"]
            if u.alive:
                res = E.fire(self, pid, "deploy", source=u, extra={"chosen_q": chosen})
                if res:
                    self.note(f"「{u.name}」部署效果：{'；'.join(res)}")
            self._after_deploy(pid, u)
            return True, "指向完成"
        if p["kind"] == "order_steps":
            res = self._run_order_steps(pid, card, p["steps"], chosen)
        else:
            res = self._resolve_order_key(pid, card,
                                          chosen=chosen[0] if chosen else None)
        self.note(f"玩家{pid} 使用指令「{card['name']}」（{card['cost']}）：{res}")
        self._cleanup()
        self._check_win()
        res = self._consume_force_end_turn(res)
        return True, res

    def _consume_force_end_turn(self, res: str) -> str:
        """指令效果要求立即结束回合（暴风雨前的宁静）→ 步骤结算完后直接交给对手"""
        if self._force_end_turn:
            self._force_end_turn = False
            res = f"{res}；立即结束回合" if res else "立即结束回合"
            if self.winner is None:
                self.note("回合被指令效果立即结束")
                self.end_turn()
        return res

    def deploy(self, pid: int, hand_index: int, slot: int = -1,
               choice: int = None) -> tuple:
        if self.pending:
            return False, "请先为上一个效果指向目标"
        ok, msg = self.can_deploy(pid, hand_index)
        if not ok:
            return False, msg
        p = self.players[pid]
        card = p.hand.pop(hand_index)
        p.kredits -= self.eff_cost(pid, card)

        if card["kind"] == R.KIND_ORDER:
            # 指令使用后进入弃牌堆（公开可见）
            p.to_discard(card)
            # 敌方反制 enemy_order 可抵消
            if self._trigger_counters(self.enemy_of(pid), "order"):
                self.note(f"玩家{pid} 的指令「{card['name']}」被反制抵消")
                return True, "指令被反制抵消"
            res = self._resolve_order(pid, card, choice)
            self.note(f"玩家{pid} 使用指令「{card['name']}」（{card['cost']}）：{res}")
            res = self._consume_force_end_turn(res)
            return True, res

        if card["kind"] == R.KIND_COUNTER:
            return False, "反制卡请在己方回合点击“激活反制”"

        # 单位：部署到支援阵线
        line = HOME_LINE[pid]
        if slot < 0 or slot >= R.LINE_CAPACITY or self.lines[line][slot] is not None:
            slot = next((i for i, s in enumerate(self.lines[line]) if s is None), -1)
        if slot < 0:
            p.kredits += self.eff_cost(pid, card)
            p.hand.insert(hand_index, card)
            return False, "支援阵线已满"
        u = Unit(card, pid)
        self._place(u, line, slot)
        self.note(f"玩家{pid} 部署「{u.name}」（{card['cost']}）→ 支援阵线 {slot + 1} 号位")
        # 统一入场词条判定（闪击 / 山地）——部署、召集、召唤一律走这里
        self._apply_entry_keywords(u, is_deploy=True)
        # 触发敌方反制 enemy_deploy
        self._trigger_counters(self.enemy_of(pid), "deploy", unit=u)
        if not u.alive:
            self._cleanup()
            return True, f"{u.name} 部署后即被消灭"
        # 部署效果脚本（「部署」是效果触发词，不是词条）
        scripts = self._deploy_scripts(card)
        if scripts:
            steps = [s for e in scripts for s in e.get("steps", [])]
            ctx = {"pid": pid, "source": u, "rng": self.rng}
            asks = E.plan_choose(self, ctx, steps)
            # 场上没有任何合法目标 → 这次部署相当于没写效果，无事发生
            if asks and not asks[0]["cands"]:
                self.note(f"「{u.name}」部署：{asks[0]['prompt']}，但没有符合条件的目标，效果未触发")
            elif asks and self._interactive_for(pid):
                prompt = self._ask(asks, "deploy", pid, card, unit=u)
                self.note(f"「{u.name}」部署：{prompt}（只有高亮单位可以点）")
                self._cleanup()
                self._check_win()
                return True, prompt
            else:
                res = E.fire(self, pid, "deploy", source=u)
                if res:
                    self.note(f"「{u.name}」部署效果：{'；'.join(res)}")
        self._after_deploy(pid, u)
        return True, f"部署 {u.name}"

    # ---------------------------------------------------------------- 指令
    def _order_steps_of(self, card: dict, choice: int = None) -> list:
        """抉择卡先定模式，再返回要执行的步骤"""
        steps = card.get("order_steps")
        if not steps and card.get("choices"):
            opts = card["choices"]
            idx = 0 if choice is None else max(0, min(len(opts) - 1, int(choice)))
            self.note(f"「{card['name']}」抉择：{opts[idx]['label']}")
            steps = opts[idx]["steps"]
        return steps

    def _resolve_order(self, pid: int, card: dict, choice: int = None) -> str:
        steps = self._order_steps_of(card, choice)
        # 手抄/特殊指令卡：用完整效果脚本（order_steps）描述，不走 key 分派
        if steps:
            ctx = {"pid": pid, "source": None, "rng": self.rng, "is_order": True}
            asks = E.plan_choose(self, ctx, steps)
            if asks and not asks[0]["cands"]:
                # 没有符合条件的目标 → 指令打出去但什么都没发生
                return "没有符合条件的目标，无事发生"
            if asks and self._interactive_for(pid):
                return self._ask(asks, "order_steps", pid, card,
                                 steps=steps, choice=choice)
            return self._run_order_steps(pid, card, steps)

        # 自动生成的指令卡：走 key 分派，目标筛选同样要跳过指令免疫单位
        which = (card.get("order_effect") or {}).get("target")
        if which in ("enemy_unit", "friendly_unit") and self._interactive_for(pid):
            cands = self._key_candidates(pid, which)
            if cands:
                ask = {"prompt": ("指向一个敌方单位" if which == "enemy_unit"
                                  else "指向一个友方单位"),
                       "cands": cands, "op": "order"}
                return self._ask([ask], "order_key", pid, card)
            return "没有可指向的目标，无事发生"
        return self._resolve_order_key(pid, card)

    def _key_candidates(self, pid: int, which: str) -> list:
        if which == "enemy_unit":
            return list(self._orderable(self.enemy_of(pid)))
        return [u for u in self.units_of(pid) if not u.is_hq]

    def _run_order_steps(self, pid: int, card: dict, steps: list,
                         chosen=None) -> str:
        # is_order：目标筛选据此跳过「无法被敌方指令指向」的单位
        ctx = {"pid": pid, "source": None, "rng": self.rng, "is_order": True,
               "chosen_q": deque(chosen) if chosen else deque()}
        res = E.run_steps(self, ctx, steps)
        self._cleanup()
        self._check_win()
        # 「本单位被敌方指令指向时」：只对真正被选中的敌方单位触发
        for uid in dict.fromkeys(ctx.get("order_targeted", [])):
            u = self._find(uid)
            if u is not None and u.alive and u.owner != pid and not u.is_hq \
                    and self._has_script(u.card, "targeted_by_order"):
                for r in E.fire(self, u.owner, "targeted_by_order", source=u):
                    self.note(f"[被指令指向] {r}")
        self._cleanup()
        return "；".join(res) or "无效果"

    def _note_order_target(self, caster: int, t: "Unit") -> None:
        """指令选中了某个敌方单位 → 触发它的「被敌方指令指向时」"""
        if t is None or not t.alive or t.is_hq or t.owner == caster:
            return
        if self._has_script(t.card, "targeted_by_order"):
            for r in E.fire(self, t.owner, "targeted_by_order", source=t):
                self.note(f"[被指令指向] {r}")

    def _orderable(self, pid: int) -> list:
        """指令可以指向的该方单位（排除「无法被敌方指令指向」的单位与总部）"""
        return [u for u in self.units_of(pid)
                if not getattr(u, "untargetable_by_orders", False) and not u.is_hq]

    def _key_target(self, pool: list, chosen, score):
        """指令 key 分派：优先用玩家指向的目标，否则自动挑最优（AI / 非交互）"""
        if chosen is not None and getattr(chosen, "alive", False) and chosen in pool:
            return chosen
        return max(pool, key=score)

    def _resolve_order_key(self, pid: int, card: dict, chosen=None) -> str:
        eff = card.get("order_effect") or {}
        key, param, target = eff.get("key"), eff.get("param", 0), eff.get("target")
        p, foe = self.players[pid], self.players[self.enemy_of(pid)]
        if key == "damage_unit":
            us = self._orderable(self.enemy_of(pid))
            if not us:
                return "无敌方单位（或无指令可指向的目标），效果落空"
            t = self._key_target(us, chosen, lambda u: u.atk)
            self._note_order_target(pid, t)
            self._direct_damage(t, param)
            self._cleanup()
            return f"对「{t.name}」造成 {param} 点伤害"
        if key == "damage_line":
            hit = [u for u in self.lines[LINE_FRONT]
                   if u and u.owner != pid and not u.is_hq
                   and not getattr(u, "untargetable_by_orders", False)]
            for u in hit:
                self._note_order_target(pid, u)
                self._direct_damage(u, param)
            self._cleanup()
            return f"对前线 {len(hit)} 个敌方单位各造成 {param} 点伤害"
        if key == "destroy_unit":
            us = self._orderable(self.enemy_of(pid))
            if not us:
                return "无敌方单位（或无指令可指向的目标），效果落空"
            t = self._key_target(us, chosen, lambda u: u.atk + u.hp)
            self._note_order_target(pid, t)
            self._destroy(t)
            self._cleanup()
            return f"消灭「{t.name}」"
        if key == "buff_unit":
            us = [u for u in self.units_of(pid) if not u.is_hq]
            if not us:
                return "无友方单位，效果落空"
            t = self._key_target(us, chosen, lambda u: u.atk)
            t.atk += param
            t.hp += param
            t.max_hp += param
            return f"「{t.name}」获得 +{param}/+{param}"
        if key == "draw":
            p.draw(param)
            return f"抽 {param} 张牌"
        if key == "gain_kredits":
            p.kredits += param
            return f"本回合临时获得 {param} 点指挥点"
        if key == "gain_slot":
            got = self.player_gain_slot(pid, param)
            return (f"指挥点上限永久 +{got}（槽位 {p.kredit_max}/{R.SLOT_CAP}，"
                    f"当前指挥点 {p.kredits}）" if got else "指挥点槽已达上限 12，无效果")
        if key == "destroy_slot":
            lost = foe.destroy_slot(param)
            return (f"敌方指挥点上限永久 -{lost}（敌方槽位 {foe.kredit_max}，"
                    f"当前指挥点 {foe.kredits}）" if lost else "敌方已无可摧毁的指挥点槽")
        if key == "heal_hq":
            p.hq.hp = min(p.hq.max_hp + 30, p.hq.hp + param)
            return f"我方总部恢复 {param} 点防御力（当前 {p.hq.hp}）"
        if key == "damage_hq":
            foe.hq.hp -= param
            self.note(f"敌方总部受到 {param} 点伤害（剩余 {foe.hq.hp}）")
            self._check_win()
            return f"对敌方总部造成 {param} 点伤害"
        if key == "return_hand":
            us = self._orderable(self.enemy_of(pid))
            if not us:
                return "无敌方单位（或无指令可指向的目标），效果落空"
            t = self._key_target(us, chosen, lambda u: u.atk + u.hp)
            self._note_order_target(pid, t)
            foe.hand.append(t.card)
            self._remove(t)
            return f"「{t.name}」返回对手手牌"
        if key == "suppress":
            us = self._orderable(self.enemy_of(pid))
            if not us:
                return "无敌方单位（或无指令可指向的目标），效果落空"
            t = self._key_target(us, chosen, lambda u: u.atk)
            self._note_order_target(pid, t)
            t.suppressed = True
            return f"压制「{t.name}」"
        return "无效果"

    # ---------------------------------------------------------------- 反制
    def activate_counter(self, pid: int, hand_index: int) -> tuple:
        if self.pending:
            return False, "请先为上一个效果指向目标"
        p = self.players[pid]
        if self.current != pid:
            return False, "只能在己方回合激活反制"
        if not (0 <= hand_index < len(p.hand)):
            return False, "手牌序号不存在"
        card = p.hand[hand_index]
        if card["kind"] != R.KIND_COUNTER:
            return False, "该卡不是反制卡"
        if card["cost"] > p.kredits:
            return False, "指挥点不足"
        p.kredits -= card["cost"]
        p.hand.pop(hand_index)
        p.counters.append({"card": card, "turns": 2})
        self.note(f"玩家{pid} 激活了一张反制（对对手隐藏）")
        return True, "反制已激活"

    def _trigger_counters(self, owner: int, event: str, unit: Unit = None) -> bool:
        """owner 的反制在 event 发生时触发；返回是否被抵消"""
        p = self.players[owner]
        blocked = False
        remain = []
        for c in p.counters:
            card = c["card"]
            trig = (card.get("cm_trigger") or {})
            if trig.get("key") != f"enemy_{event}":
                remain.append(c)
                continue
            param = trig.get("param", 0)
            if event == "deploy" and unit:
                self._direct_damage(unit, max(1, param))
                self.note(f"玩家{owner} 的反制触发：「{card['name']}」对「{unit.name}」造成 {param} 点伤害")
            elif event == "attack" and unit:
                self._direct_damage(unit, max(1, param))
                self.note(f"玩家{owner} 的反制触发：「{card['name']}」对「{unit.name}」造成 {param} 点伤害")
            elif event == "order":
                blocked = True
                p.draw(1)
                self.note(f"玩家{owner} 的反制触发：「{card['name']}」抵消了指令并抽 1 张牌")
            self._cleanup()
        p.counters = remain
        return blocked

    # ---------------------------------------------------------------- 移动
    def can_move(self, pid: int, uid: int) -> tuple:
        u = self._find(uid)
        if not u or u.owner != pid:
            return False, "找不到该单位"
        if self.current != pid:
            return False, "不是你的回合"
        if not u.can_act_now() or u.moves_left <= 0:
            return False, "本回合已无法移动"
        if u.line != HOME_LINE[pid]:
            return False, "只能从支援阵线移动到前线"
        ctrl = self.frontline_controller()
        if ctrl is not None and ctrl != pid:
            return False, "敌方控制着前线，必须先消灭前线敌军"
        if self._free_slots(LINE_FRONT) == 0:
            return False, "前线已满"
        if u.op_cost > self.players[pid].kredits:
            return False, "指挥点不足"
        return True, ""

    def move(self, pid: int, uid: int, slot: int = -1) -> tuple:
        if self.pending:
            return False, "请先为上一个效果指向目标"
        ok, msg = self.can_move(pid, uid)
        if not ok:
            return False, msg
        u = self._find(uid)
        p = self.players[pid]
        p.kredits -= u.op_cost
        if slot < 0 or slot >= R.LINE_CAPACITY or self.lines[LINE_FRONT][slot] is not None:
            slot = next((i for i, s in enumerate(self.lines[LINE_FRONT]) if s is None), -1)
        self.lines[u.line][u.slot] = None
        self._place(u, LINE_FRONT, slot)
        u.moves_left -= 1
        u.has_acted_ever = True
        if not u.spec.get("move_and_attack"):
            u.attacks_left = 0       # 非坦克：移动后本回合不能再攻击
        if u.has(R.KW_SMOKE):
            u.keywords.remove(R.KW_SMOKE)   # 前线单位不能保持烟幕
        self.note(f"玩家{pid} 「{u.name}」移动 → 前线 {slot + 1} 号位")
        # 移到前线会触发全场「友方单位移至前线时」脚本（moved = 刚移动的单位）
        E.fire_all(self, pid, "move_front", extra={"moved": u})
        return True, f"{u.name} 移动到前线"

    # ---------------------------------------------------------------- 攻击
    def _find(self, uid: int) -> Optional[Unit]:
        for line in self.lines:
            for u in line:
                if u and u.uid == uid:
                    return u
        return None

    def _is_guarded(self, target: Unit) -> bool:
        """相邻（同阵线左右格）存在友方「守护」单位，且目标自身没有守护"""
        if target.has(R.KW_GUARD):
            return False
        for d in (-1, +1):
            s = target.slot + d
            if 0 <= s < R.LINE_CAPACITY:
                n = self.lines[target.line][s]
                if n and n.owner == target.owner and n.has(R.KW_GUARD):
                    return True
        return False

    def _intercepted(self, attacker: Unit, target_line: int) -> bool:
        """轰炸机：目标阵线有敌方战斗机时无法攻击该阵线其他目标"""
        if attacker.unit_type != R.UNIT_BOMBER:
            return False
        for u in self.lines[target_line]:
            if u and u.owner != attacker.owner and u.unit_type == R.UNIT_FIGHTER:
                return True
        return False

    def legal_targets(self, pid: int, uid: int) -> list:
        """返回该单位当前可攻击的目标列表 [{"uid":...}|{"hq":pid}]"""
        u = self._find(uid)
        if not u or u.owner != pid or self.current != pid:
            return []
        if not u.can_act_now() or u.attacks_left <= 0:
            return []
        out = []
        spec = u.spec
        if spec.get("adjacent_only"):
            tl = u.line + DIR[pid]
            lines = [tl] if 0 <= tl <= 2 else []
        else:
            lines = [i for i in range(3) if i != u.line]
        for tl in lines:
            for t in self.lines[tl]:
                if not t or t.owner == pid:
                    continue
                if t.smokescreen_active:
                    continue
                # 「本单位在支援阵线时无法被攻击」：站在己方支援阵线时不可被选为目标
                if t.untargetable_in_support and t.line == HOME_LINE[t.owner]:
                    continue
                if self._is_guarded(t) and not spec.get("ignores_guard"):
                    continue
                if t.is_hq and not self._can_hit_hq(u):
                    continue
                if self._intercepted(u, tl) and not (t.unit_type == R.UNIT_FIGHTER):
                    continue
                out.append({"uid": t.uid, "name": t.name, "line": tl,
                            "is_hq": t.is_hq, "atk": t.eff_atk, "hp": t.hp})
        return out

    def _can_hit_hq(self, u: Unit) -> bool:
        spec = u.spec
        if u.no_hq_turn == self.turn:
            return False     # 本回合无法攻击敌方总部（B2-ME 部署限制）
        if not spec.get("can_hit_hq"):
            return False
        if spec.get("adjacent_only") and u.line != LINE_FRONT:
            return False     # 步兵/坦克/直升机必须位于前线才能攻击总部
        if self._is_guarded(self.players[self.enemy_of(u.owner)].hq) \
                and not spec.get("ignores_guard"):
            return False
        return True

    def attack(self, pid: int, uid: int, target_uid: int = None,
               target_hq: bool = False) -> tuple:
        if self.pending:
            return False, "请先为上一个效果指向目标"
        u = self._find(uid)
        if not u or u.owner != pid or self.current != pid:
            return False, "无法操作该单位"
        if not u.can_act_now() or u.attacks_left <= 0:
            return False, "本回合已无法攻击"
        if u.op_cost > self.players[pid].kredits:
            return False, "指挥点不足"
        legal = self.legal_targets(pid, uid)
        if not legal:
            return False, "没有合法目标"

        if target_hq:
            tgt = self.players[self.enemy_of(pid)].hq
            if not any(t["is_hq"] for t in legal):
                return False, "无法攻击敌方总部"
        else:
            tgt = self._find(target_uid)
            if tgt is None or not any(t["uid"] == target_uid for t in legal):
                return False, "目标不合法"

        self.players[pid].kredits -= u.op_cost
        u.attacks_left -= 1
        u.has_acted_ever = True
        if not u.spec.get("move_and_attack"):
            u.moves_left = 0      # 坦克可先攻击再移动
        if u.has(R.KW_SMOKE):
            u.keywords.remove(R.KW_SMOKE)
        # 敌方反制 enemy_attack
        self._trigger_counters(self.enemy_of(pid), "attack", unit=u)
        if not u.alive:
            self._cleanup()
            return True, "攻击单位被反制消灭"

        if tgt.is_hq:
            self.note(f"玩家{pid} 「{u.name}」攻击敌方总部")
            if self._has_script(u.card, "attack"):
                for r in E.fire(self, u.owner, "attack", source=u):
                    self.note(f"[攻击时] {r}")
            # 「本单位攻击敌方总部时」（虎王4型D一类）
            if self._has_script(u.card, "attack_hq"):
                for r in E.fire(self, u.owner, "attack_hq", source=u):
                    self.note(f"[攻击敌方总部] {r}")
            dealt = u.eff_atk
            bonus = self.aura_dmg_bonus(u)
            if bonus:
                dealt += bonus
                self.note(f"「{u.name}」的伤害提升 {bonus} 点（{u.eff_atk} → {dealt}）")
            mul = self.dmg_mul(u, tgt)
            if mul != 1:
                self.note(f"「{u.name}」对总部伤害 ×{mul}（{dealt} → {dealt * mul}）")
                dealt *= mul
            # 「敌方回合中，友方总部具有免疫」（加里宁格勒第9师一类）
            if self.hq_immune(tgt.owner):
                self.note(f"玩家{tgt.owner} 总部在敌方回合具有免疫，攻击被抵消")
                return True, "敌方总部具有免疫，攻击被抵消"
            tgt.hp -= dealt
            self.note(f"造成 {dealt} 点伤害（总部剩余 {max(tgt.hp, E.hq_floor_of(self, tgt.owner))}）")
            self._check_win()
            return True, f"总部受到 {dealt} 点伤害"

        self._combat(u, tgt)
        self._cleanup()
        self._check_win()
        return True, "攻击完成"

    def _combat(self, a: Unit, d: Unit):
        self.note(f"玩家{a.owner} 「{a.name}」({a.eff_atk}/{a.hp}) 攻击 "
                  f"「{d.name}」({d.eff_atk}/{d.hp})")
        # 攻击时触发（如「本单位攻击时，使友方卡组顶单位获得 +2/+1」；
        # extra 里的 attack_target 供「攻击敌方单位时，将其抑制」一类指向被攻击者）
        if self._has_script(a.card, "attack"):
            res = E.fire(self, a.owner, "attack", source=a,
                         extra={"attack_target": d})
            for r in res:
                self.note(f"[攻击时] {r}")
        # 被攻击时触发（如「本单位被攻击时，抽一张牌」）
        if not d.is_hq and self._has_script(d.card, "attacked"):
            res = E.fire(self, d.owner, "attacked", source=d,
                         extra={"attacker": a})
            for r in res:
                self.note(f"[被攻击] {r}")
        # 伏击（冲击可无视）
        if d.has(R.KW_AMBUSH) and d.ambush_turn != self.turn and not a.has(R.KW_SHOCK):
            d.ambush_turn = self.turn
            self.note(f"「{d.name}」伏击！先对「{a.name}」造成 {d.eff_atk} 点伤害")
            self._combat_damage(a, d.eff_atk, from_unit=d)
            if not a.alive:
                self.note(f"「{a.name}」被伏击消灭，攻击中止")
                return
        # 攻击者造成伤害
        if a.has(R.KW_SHOCK) and not a.shock_used:
            self.note(f"「{a.name}」冲击：本次攻击不受反击伤害且无视伏击")
        self._combat_damage(d, a.eff_atk, from_unit=a)
        # 击杀触发（V-1 密史脱拉一类「消灭目标后强化自身」）
        if not d.alive and not d.is_hq and a.alive:
            if self._has_script(a.card, "attack_kill"):
                res = E.fire(self, a.owner, "attack_kill", source=a,
                             extra={"killed": d})
                for r in res:
                    self.note(f"[击杀] {r}")
            # 波斯走廊一类：本单位击杀敌方单位时，触发一次其他友方单位亡计
            if a.flags.get("ally_death_on_kill"):
                self._trigger_ally_death(a)
            self._cleanup()
        # 反击
        if a.alive and d.alive and not d.is_hq:
            self._counterattack(a, d)
        if a.has(R.KW_SHOCK) and not a.shock_used:
            a.shock_used = True
            a.keywords = [k for k in a.keywords if k != R.KW_SHOCK]

    def _counterattack(self, a: Unit, d: Unit):
        spec = a.spec
        if a.has(R.KW_SHOCK) and not a.shock_used:
            return
        if spec.get("no_counter_taken"):
            # 轰炸机攻击战斗机时仍会吃反击
            if a.unit_type == R.UNIT_BOMBER and d.unit_type == R.UNIT_FIGHTER:
                pass
            else:
                self.note(f"「{a.name}」不受反击伤害")
                return
        if not d.alive:
            return
        if d.eff_atk <= 0:
            return
        self.note(f"「{d.name}」对「{a.name}」造成 {d.eff_atk} 点反击伤害")
        self._combat_damage(a, d.eff_atk, from_unit=d, counter=True)

    # ---------------------------------------------------------------- 伤害
    def _combat_damage(self, target: Unit, amount: int, from_unit: Unit = None,
                       counter: bool = False):
        """造成的伤害（受重甲减免，攻击者侧可享光环伤害加成与伤害倍率）"""
        if from_unit is not None and not counter:
            bonus = self.aura_dmg_bonus(from_unit)
            if bonus:
                self.note(f"「{from_unit.name}」的伤害提升 {bonus} 点（{amount} → {amount + bonus}）")
                amount += bonus
            mul = self.dmg_mul(from_unit, target)
            if mul != 1:
                base = amount
                amount = amount * mul
                kind = "总部" if target.is_hq else "陆军"
                self.note(f"「{from_unit.name}」对{kind}伤害 ×{mul}（{base} → {amount}）")
        if from_unit is not None and not from_unit.inhibited:
            vs_air = int(from_unit.card.get("vs_air_atk", 0) or 0)
            if vs_air and target.unit_type in AIR_TYPES:
                # 「对抗空军时 +N 攻击力」：主动攻击与反击都算对抗
                self.note(f"「{from_unit.name}」对抗空军 +{vs_air}（{amount} → {amount + vs_air}）")
                amount += vs_air
            # 「对某类单位造成的伤害 +N」（如「对步兵造成的伤害 +1」）：
            # 主动攻击与反击都算
            vsb = from_unit.card.get("vs_type_bonus") or {}
            vts, vbn = vsb.get("unit_types") or [], int(vsb.get("bonus", 0))
            if vbn and not target.is_hq and target.unit_type in vts:
                tname = R.unit_type_name(target.unit_type)
                self.note(f"「{from_unit.name}」对{tname}伤害 +{vbn}"
                          f"（{amount} → {amount + vbn}）")
                amount += vbn
        pierce = (from_unit is not None and not from_unit.inhibited
                  and from_unit.card.get("pierce_armor"))
        armor = 0 if pierce else target.armor()
        if armor and pierce:
            self.note(f"「{from_unit.name}」无视重甲：不减免伤害")
        amount = max(0, amount - armor)
        if armor:
            self.note(f"「{target.name}」重甲 {armor}：减免后受到 {amount} 点伤害")
        self._apply_damage(target, amount)

    def _direct_damage(self, target: Unit, amount: int):
        """效果伤害（不触发反击，不受重甲减免影响之外的规则同）"""
        self._apply_damage(target, amount)

    def _apply_damage(self, target: Unit, amount: int):
        if amount <= 0 or not target.alive:
            return
        if target.has(R.KW_IMMUNE):
            self.note(f"「{target.name}」具有免疫，{amount} 点伤害被抵消")
            return
        # 「敌方回合中，友方总部具有免疫」（加里宁格勒第9师一类）：
        # 覆盖指令伤害 / 随机分配的伤害 / 总部直接受击等一切经过此处的伤害
        if target.is_hq and self.hq_immune(target.owner):
            self.note(f"玩家{target.owner} 总部在敌方回合具有免疫，{amount} 点伤害被抵消")
            return
        target.hp -= amount
        # 伤害优先消耗「增益带来的血量」（抑制时据此扣回，且不把已损失的血量补回）
        target.hp_buff = max(0, getattr(target, "hp_buff", 0) - amount)
        if target.has(R.KW_MOBILIZE):
            target.keywords.remove(R.KW_MOBILIZE)
            self.note(f"「{target.name}」受到伤害，失去动员")
        if target.hp <= 0:
            self._destroy(target)
        elif self._has_script(target.card, "damaged"):
            # 「本单位受伤时」（第83侦察营一类）：受到伤害且未被消灭时触发
            for r in E.fire(self, target.owner, "damaged", source=target):
                self.note(f"[受伤] {r}")

    def _trigger_ally_death(self, killer: Unit):
        """
        波斯走廊一类：「本单位攻击并消灭敌方单位时，触发一次其他友方单位亡计」。
        从除 killer 外的友方单位里挑一个带亡计脚本的，触发一次它的亡计（不真的消灭它）。
        限深防止亡计连锁递归。
        """
        depth = getattr(self, "_ally_death_depth", 0)
        if depth >= MAX_DEATH_CHAIN:
            return
        cands = [x for x in self.units_of(killer.owner)
                 if x is not killer and x.alive and not x.is_hq
                 and self._has_script(x.card, "death")]
        if not cands:
            return
        ally = E.auto_choose(cands)
        self._ally_death_depth = depth + 1
        try:
            res = E.fire(self, ally.owner, "death", source=ally)
            if res:
                self.note(f"[友方亡计] 「{killer.name}」击杀触发「{ally.name}」亡计："
                          f"{'；'.join(res)}")
        finally:
            self._ally_death_depth = depth

    def _destroy(self, u: Unit):
        """
        消灭一个单位。亡计是【效果触发词】（不是词条），所以任何消灭方式都照常触发，
        战斗里也一样（战斗只豁免词条与单位类型，效果照常生效）。
        """
        if not u.alive:
            return
        self.note(f"「{u.name}」被消灭")
        # 单位被消灭进入弃牌堆（公开可见）；总部的卡不入弃牌堆
        if not u.is_hq:
            self.players[u.owner].to_discard(u.card)
        # 亡计（被消灭时）效果脚本
        if self._has_script(u.card, "death") and self._death_depth < MAX_DEATH_CHAIN:
            self._death_depth += 1
            try:
                res = E.fire(self, u.owner, "death", source=u)
                if res:
                    self.note(f"「{u.name}」亡计：{'；'.join(res)}")
            finally:
                self._death_depth -= 1
        # 本回合临时监听器：敌方单位被消灭时（拼死一搏一类）
        for ls in list(self.round_listeners):
            if ls.get("trigger") != "enemy_destroy" or ls.get("turn") != self.turn:
                continue
            if u.owner == ls["pid"]:
                continue  # 监听者自己的单位不算「敌方单位」
            ctx = {"pid": ls["pid"], "source": None, "rng": self.rng,
                   "trigger": "enemy_destroy"}
            res = E.run_steps(self, ctx, ls.get("steps") or [])
            for r in res:
                self.note(f"[本回合监听] {r}")
        self._cleanup()
        self._remove(u)

    def _cleanup(self):
        for line in self.lines:
            for u in line:
                if u and not u.alive:
                    self._remove(u)
        # 前线空了则归属中立
        ctrl = self.frontline_controller()
        if ctrl is None:
            pass

    def _check_win(self):
        for p in (0, 1):
            # 总部防御下限（如枪骑兵「本单位在前线时，友方总部防御力无法降至 1 以下」）
            fl = 0 if p in self.hq_unprotected else self.hq_floor(p)
            if fl and self.players[p].hq.hp < fl:
                self.note(f"玩家{p} 总部受保护：防御力无法降至 {fl} 以下")
                self.players[p].hq.hp = fl
            if self.players[p].hq.hp <= 0 and self.winner is None:
                self.winner = self.enemy_of(p)
                self.note(f"★ 玩家{p} 总部被摧毁，玩家{self.winner} 获胜！")

    # ---------------------------------------------------------------- 视图
    def snapshot(self, viewer: int = 0) -> dict:
        def line_view(idx: int) -> list:
            out = []
            for s, u in enumerate(self.lines[idx]):
                out.append(u.to_dict() if u else None)
            return out

        p = self.players[viewer]
        foe = self.players[self.enemy_of(viewer)]

        def discard_view(cards: list) -> list:
            """弃牌堆公开：双方都能看到弃了什么牌（含卡名/费用/类型/攻防/文本）"""
            return [{"id": c.get("id"), "name": c.get("name"), "kind": c.get("kind"),
                     "kind_name": R.KIND_NAME.get(c.get("kind"), ""),
                     "cost": c.get("cost"), "atk": c.get("atk", 0), "hp": c.get("hp", 0),
                     "op_cost": c.get("op_cost", 0), "rarity": c.get("rarity"),
                     "country_name": c.get("country_name", ""), "weight": c.get("weight"),
                     "text": c.get("text", "")} for c in cards]

        return {
            "seed": self.seed, "turn": self.turn, "current": self.current,
            "winner": self.winner,
            "lines": [line_view(0), line_view(1), line_view(2)],
            "frontline_controller": self.frontline_controller(),
            "me": {
                "pid": viewer, "kredits": p.kredits, "kredit_max": p.kredit_max,
                "hp": p.hq.hp, "deck": len(p.deck), "hand": [
                    {"i": i, "id": c["id"], "name": c["name"], "cost": c["cost"],
                     "eff_cost": self.eff_cost(viewer, c),
                     "cost_mod": self.hand_cost_bonus(viewer, c),
                     "kind": c["kind"], "kind_name": R.KIND_NAME.get(c["kind"], ""),
                     "unit_type": c.get("unit_type"),
                     "unit_type_name": c.get("unit_type_name", ""),
                     "atk": c.get("atk", 0), "hp": c.get("hp", 0),
                     "op_cost": c.get("op_cost", 0),
                     "rarity": c.get("rarity"), "rarity_name": R.rarity_name(c.get("rarity", "standard")),
                     "country_name": c.get("country_name", ""),
                     "weight": c.get("weight"),
                     "text": c.get("text", ""),
                     "choices": [o.get("label", "") for o in (c.get("choices") or [])]}
                    for i, c in enumerate(p.hand)],
                "counters": len(p.counters),
                "discard": discard_view(p.discard),
            },
            "foe": {
                "pid": self.enemy_of(viewer), "kredits": foe.kredits,
                "kredit_max": foe.kredit_max, "hp": foe.hq.hp,
                "deck": len(foe.deck), "hand": len(foe.hand),
                "counters": len(foe.counters),
                "discard": discard_view(foe.discard),
            },
            "log": self.log[-40:],
            # 我方单位可攻击目标（供 UI 高亮）
            "targets": {str(u.uid): self.legal_targets(viewer, u.uid)
                        for u in self.units_of(viewer)},
            # 等待指向的效果（只在轮到本人时下发，前端据此高亮 / 变暗）
            "pending": self._pending_view(viewer),
        }

    def _pending_view(self, viewer: int):
        p = self.pending
        if not p or p["pid"] != viewer or p["i"] >= len(p["asks"]):
            return None
        ask = p["asks"][p["i"]]
        return {"prompt": ask["prompt"],
                "card": p["card"].get("name", ""),
                "candidates": [u.uid for u in ask["cands"]],
                "remain": len(p["asks"]) - p["i"]}
