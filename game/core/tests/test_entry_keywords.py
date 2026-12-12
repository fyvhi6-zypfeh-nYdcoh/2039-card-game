# -*- coding: utf-8 -*-
"""
单位入场词条统一判定 —— 端到端验证
====================================
任何单位进入战场（玩家部署 / 亡计召集 / 效果召唤加入阵线）
都必须经过 battle._apply_entry_keywords，确保入场词条一致生效：
  - 闪击：入场当回合即可移动 / 攻击
  - 山地：按友方场上其他山地单位数获得 +1/+1
其余词条（守护/重甲/伏击/烟幕/奋战/动员/冲击/免疫）为被动或回合触发，
靠 has() 动态判定，无需入场处理。
"""
import os
import sys

_HERE = os.path.abspath(__file__)
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
sys.path.insert(0, _ROOT)

from game.core import battle as B           # noqa: E402
from game.core import rules as R            # noqa: E402
from game.core.tests.test_manual_wuhei import (  # noqa: E402
    POOL, make_battle, put, unit_card)

PASS = FAIL = 0


def check(cond, label, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓ " + label)
    else:
        FAIL += 1
        print("  ✗ " + label + ("  << " + str(extra) if extra else ""))


def make_blitz_card(fid="blz", atk=3, hp=3, name="测试闪击机"):
    c = unit_card(fid, R.UNIT_FIGHTER, atk, hp, name=name)
    c["keywords"] = [R.KW_BLITZ]
    return c


def make_mountain_card(fid="mtn", atk=2, hp=3, name="测试山地营"):
    c = unit_card(fid, R.UNIT_INFANTRY, atk, hp, name=name)
    c["keywords"] = [R.KW_MOUNTAIN]
    return c


def test_summon_path():
    print("\n[1] 效果召唤路径：入场词条必须判定")
    b = make_battle()

    # 召唤自带闪击的单位（非部署）
    blitz = make_blitz_card()
    b.pool[blitz["id"]] = blitz
    u = b.summon(0, blitz, B.LINE_P0_SUPPORT)
    check(u is not None, "召唤成功")
    check(u.can_act_now(), "召唤的闪击单位当回合可行动",
          (u.moves_left, u.attacks_left, u.just_deployed))
    check(u.moves_left > 0 and u.attacks_left > 0, "召唤闪击单位有行动次数")

    # 召唤不带闪击的普通单位：应保持刚入场、不能立刻行动
    plain = unit_card("plain", R.UNIT_INFANTRY, 2, 4, name="普通步兵")
    b.pool[plain["id"]] = plain
    pu = b.summon(0, plain, B.LINE_P0_SUPPORT)
    check(not pu.can_act_now(), "召唤的普通单位当回合不能行动（无闪击）",
          (pu.moves_left, pu.attacks_left, pu.just_deployed))

    # 召唤山地单位：按已有山地队友数加成
    m0 = make_mountain_card("m0")
    b.pool[m0["id"]] = m0
    mu0 = b.summon(0, m0, B.LINE_P0_SUPPORT)
    check(mu0.atk == 2 and mu0.hp == 3, "召唤的首个山地单位无队友不加成",
          (mu0.atk, mu0.hp))
    m1 = make_mountain_card("m1")
    b.pool[m1["id"]] = m1
    mu1 = b.summon(0, m1, B.LINE_P0_SUPPORT)
    check(mu1.atk == 3 and mu1.hp == 4, "召唤的第二个山地单位 +1/+1",
          (mu1.atk, mu1.hp))


def test_deploy_path():
    print("\n[2] 玩家部署路径：入场词条判定不变")
    b = make_battle()
    blitz = make_blitz_card("blz2")
    b.pool[blitz["id"]] = blitz
    b.players[0].hand.append(blitz)
    b.players[0].kredits = 12
    idx = len(b.players[0].hand) - 1
    ok, msg = b.deploy(0, idx)
    check(ok, "闪击单位部署成功", msg)
    u = [x for x in b.units_of(0) if x.name == "测试闪击机"][0]
    check(u.can_act_now(), "部署的闪击单位当回合可行动")
    check(getattr(u, "just_deployed", False), "部署路径保留「刚部署」标记")


def test_all_paths_use_same_entry():
    print("\n[3] 统一入口：三条入场路径都调用 _apply_entry_keywords")
    b = make_battle()

    called = {"n": 0}
    orig = b._apply_entry_keywords

    def spy(u, is_deploy=False):
        called["n"] += 1
        return orig(u, is_deploy=is_deploy)
    b._apply_entry_keywords = spy

    # 路径1：deploy
    blitz = make_blitz_card("blz3")
    b.pool[blitz["id"]] = blitz
    b.players[0].hand.append(blitz)
    b.players[0].kredits = 12
    b.deploy(0, len(b.players[0].hand) - 1)
    n1 = called["n"]

    # 路径2：summon
    plain = unit_card("plain2", R.UNIT_INFANTRY, 2, 4, name="召唤步兵")
    b.pool[plain["id"]] = plain
    b.summon(0, plain, B.LINE_P0_SUPPORT)
    n2 = called["n"]

    check(n1 >= 1, "部署路径经过统一入场入口", n1)
    check(n2 >= 2, "召唤路径经过统一入场入口", n2)


if __name__ == "__main__":
    test_summon_path()
    test_deploy_path()
    test_all_paths_use_same_entry()
    print("\n" + "=" * 52)
    print(f"通过 {PASS} 项，失败 {FAIL} 项")
    print("=" * 52)
    sys.exit(1 if FAIL else 0)
