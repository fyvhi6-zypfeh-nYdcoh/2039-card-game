# -*- coding: utf-8 -*-
"""2039 v2 简易 AI（用于人机对战 / 平衡性模拟）"""

from . import rules as R
from .battle import Battle, Unit, LINE_FRONT, HOME_LINE


def _score_attack(b: Battle, a: Unit, t) -> float:
    """评估一次攻击的收益"""
    spec = a.spec
    if t.get("is_hq"):
        return 10 + a.atk * 1.2
    hp, atk = t["hp"], t["atk"]
    kill = a.atk >= hp
    # 反击
    counter = 0
    if not spec.get("no_counter_taken"):
        counter = atk
    elif a.unit_type == R.UNIT_BOMBER and atk > 0 and t.get("unit_type") == R.UNIT_FIGHTER:
        counter = atk
    lose = a.hp - min(a.hp, a.hp - (counter - (a.armor() if hasattr(a, "armor") else 0)))
    die = counter >= a.hp
    s = 0.0
    if kill:
        s += 8 + (atk + hp) * 0.7
    else:
        s += a.atk * 0.5
    if die:
        s -= 9 + a.atk * 0.6
    else:
        s -= counter * 0.35
    return s


def ai_take_turn(b: Battle, pid: int, max_actions: int = 40) -> int:
    """执行一个回合，返回行动次数"""
    acts = 0
    if b.winner is not None or b.current != pid:
        return acts

    # 1) 出牌：优先低费单位铺场，其次指令
    played = True
    while played and acts < max_actions:
        played = False
        p = b.players[pid]
        idxs = sorted(range(len(p.hand)),
                      key=lambda i: (p.hand[i]["kind"] != R.KIND_UNIT, p.hand[i]["cost"]))
        for i in idxs:
            ok, _ = b.can_deploy(pid, i)
            if ok:
                card = p.hand[i]
                if card["kind"] == R.KIND_ORDER:
                    # 只在场面有敌方单位或能斩杀时用伤害类指令
                    eff = (card.get("order_effect") or {}).get("key")
                    foes = b.units_of(b.enemy_of(pid))
                    if eff in ("damage_unit", "destroy_unit", "return_hand", "suppress") and not foes:
                        continue
                    if eff == "damage_hq" and b.players[b.enemy_of(pid)].hq.hp > card.get("cost", 0):
                        pass
                ok2, msg = b.deploy(pid, i)
                if ok2:
                    acts += 1
                    played = True
                    break
        if not played:
            break

    # 2) 攻击：能打总部优先
    for u in sorted(b.units_of(pid), key=lambda x: -x.atk):
        if b.winner is not None:
            break
        while u.alive and u.attacks_left > 0 and u.can_act_now() and acts < max_actions:
            tg = b.legal_targets(pid, u.uid)
            if not tg:
                break
            best = max(tg, key=lambda t: _score_attack(b, u, t))
            ok, _ = b.attack(pid, u.uid,
                             target_uid=None if best["is_hq"] else best["uid"],
                             target_hq=bool(best["is_hq"]))
            if not ok:
                break
            acts += 1

    # 3) 推进前线
    if b.winner is None:
        ctrl = b.frontline_controller()
        if ctrl != b.enemy_of(pid) and not any(
                x.owner == pid and x.line == LINE_FRONT for x in b.units_of(pid)):
            for u in sorted(b.units_of(pid), key=lambda x: -(x.atk + x.hp)):
                ok, _ = b.can_move(pid, u.uid)
                if ok and b.players[pid].kredits >= u.op_cost:
                    b.move(pid, u.uid)
                    acts += 1
                    break

    return acts
