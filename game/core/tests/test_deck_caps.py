# -*- coding: utf-8 -*-
"""卡组构筑规则测试 —— 同名上限（金卡 1 / 银卡 2 / 优秀 3 / 普通 4）、
按卡名统计、开局裁剪（sanitize）、自动构筑不越界。

对应本次修复：构筑界面能塞进多张金卡/银卡。
"""
import os
import sys
import copy
import random
from collections import Counter

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from game.core import deck as D   # noqa: E402
from game.core import rules as R  # noqa: E402
from game.core import battle as B  # noqa: E402
from game.core import ai as AI    # noqa: E402

POOL = D.load_pool()
N_OK = N_BAD = 0


def check(cond, msg, extra=None):
    global N_OK, N_BAD
    if cond:
        N_OK += 1
        print(f"  ✓ {msg}")
    else:
        N_BAD += 1
        print(f"  ✗ {msg}" + (f"  → {extra}" if extra is not None else ""))


def picks(rarity, country="baqian", n=3):
    out = [c for c in POOL.values()
           if c["rarity"] == rarity and c["country"] == country and c["kind"] != R.KIND_HQ]
    return out[:n]


def legal_deck():
    """一套合法的 40 张（白迁主国）"""
    return D.auto_build("baqian", POOL, seed=7)


def with_copies(base, card, n):
    """把 base 卡组里某张卡替换成 n 张（其余用别的卡补齐到 40 张）"""
    deck = copy.deepcopy(base)
    others = [c for c in deck["cards"] if c != card["id"]]
    keep = others[:40 - n]
    deck["cards"] = keep + [card["id"]] * n
    return deck


# ------------------------------------------------------------------ 同名上限
def t_caps():
    print("[同名上限：金卡 1 / 银卡 2 / 优秀 3 / 普通 4]")
    base = legal_deck()
    assert D.validate(base, POOL)["ok"], D.validate(base, POOL)["errors"]

    for rarity, cap in (("elite", 1), ("special", 2), ("limited", 3), ("standard", 4)):
        card = picks(rarity)[0]
        ok_deck = with_copies(base, card, cap)
        v_ok = D.validate(ok_deck, POOL)
        check(not v_ok["hard"], f"{R.rarity_name(rarity)}带满 {cap} 张不触发硬违规",
              v_ok["hard"])

        bad_deck = with_copies(base, card, cap + 1)
        v_bad = D.validate(bad_deck, POOL)
        check(bool(v_bad["hard"]), f"{R.rarity_name(rarity)}带 {cap + 1} 张被判超限",
              v_bad["errors"])
        check(any(card["name"] in m for m in v_bad["hard"]),
              f"超限提示里点名了「{card['name']}」", v_bad["hard"])
        check(not v_bad["ok"], "超限卡组整体不合法")


def t_name_based():
    print("[同名按卡名统计：同名不同 id 也不能叠加]")
    # 造一个假卡池：两张不同的卡共用一个名字，稀有度 elite（上限 1）
    fake = dict(POOL)
    a = copy.deepcopy(picks("elite")[0])
    b = copy.deepcopy(picks("elite")[0])
    a["id"], b["id"] = "fake_a", "fake_b"
    a["name"] = b["name"] = "测试·同名金卡"
    fake["fake_a"], fake["fake_b"] = a, b
    deck = {"hq": "hq_baqian", "main": "baqian", "cards": ["fake_a", "fake_b"]}
    v = D.validate(deck, fake)
    check(bool(v["hard"]), "同名的两张不同 id 合起来算 2 张 → 超限", v["errors"])
    check(v["stats"]["total"] == 2, "统计仍按张数算", v["stats"]["total"])


def t_sanitize():
    print("[开局裁剪 sanitize]")
    base = legal_deck()
    gold = picks("elite")[0]
    silver = picks("special")[0]
    others = [c for c in base["cards"] if c not in (gold["id"], silver["id"])]
    bad = copy.deepcopy(base)
    bad["cards"] = others[:33] + [gold["id"]] * 3 + [silver["id"]] * 4
    check(len(bad["cards"]) == 40, "构造的违规卡组正好 40 张", len(bad["cards"]))

    fixed, notes = D.sanitize(bad, POOL)
    cnt = Counter(fixed["cards"])
    check(cnt[gold["id"]] == 1, f"金卡裁到 1 张（实际 {cnt[gold['id']]}）")
    check(cnt[silver["id"]] == 2, f"银卡裁到 2 张（实际 {cnt[silver['id']]}）")
    check(len(notes) > 0 and any("上限" in n for n in notes), "裁剪有说明", notes[:2])
    check(not D.validate({"hq": "hq_baqian", "main": "baqian", "cards": fixed["cards"]},
                         POOL)["hard"], "裁剪后不再有硬违规")

    # 未知 id / 总部卡误入 / 坏总部
    dirty = copy.deepcopy(base)
    dirty["cards"] = dirty["cards"][:38] + ["nope_xx", "hq_baqian"]
    dirty["hq"] = "hq_nope"
    fixed2, notes2 = D.sanitize(dirty, POOL)
    check("nope_xx" not in fixed2["cards"], "未知 id 被移除")
    check("hq_baqian" not in fixed2["cards"], "总部卡被移出战斗卡列表")
    check(fixed2["hq"] == "hq_baqian", "坏总部自动回退到主国总部", fixed2["hq"])
    check(len(fixed2["cards"]) == 38, "其余卡原样保留", len(fixed2["cards"]))


def t_auto_build():
    print("[自动构筑不越界]")
    bad = 0
    for i in range(40):
        dk = D.auto_build("baqian", POOL, seed=i)
        v = D.validate(dk, POOL)
        if v["hard"]:
            bad += 1
            print("   ", v["hard"][:2])
    check(bad == 0, "40 次自动构筑 0 次越界", bad)

    # 带 2 个盟国
    bad2 = 0
    for i in range(20):
        dk = D.auto_build("wuhei", POOL, ["baqian", "najia"], seed=100 + i)
        if D.validate(dk, POOL)["hard"]:
            bad2 += 1
    check(bad2 == 0, "带 2 个盟国的自动构筑同样不越界", bad2)


def t_battle_uses_sanitized():
    print("[开局不会带违规卡组上桌]")
    base = legal_deck()
    gold = picks("elite")[0]
    bad = with_copies(base, gold, 4)
    fixed, notes = D.sanitize(bad, POOL)
    b = B.Battle(fixed, D.auto_build("wuhei", POOL, seed=3), POOL, seed=11)
    b.start_game()
    mine = Counter(c["id"] for c in b.players[0].deck) + Counter(c["id"] for c in b.players[0].hand)
    check(mine[gold["id"]] == 1, f"实战牌库里金卡只有 1 张（{mine[gold['id']]}）")
    check(len(notes) > 0, "有裁剪记录", notes[:1])


def t_frontend_rules():
    print("[前端上限表与服务端一致]")
    js = open(os.path.join(os.path.dirname(__file__), "..", "..", "..",
                           "v2_web", "app.js"), encoding="utf-8").read()
    check("const RARCAP = {elite: 1, special: 2, limited: 3, standard: 4}" in js,
          "前端 RARCAP = 1/2/3/4")
    check("CAP_FIXED = {elite: 1, special: 2}" in js, "前端硬规则 elite=1 / special=2")
    for k, v in (("elite", 1), ("special", 2), ("limited", 3), ("standard", 4)):
        check(R.max_copies(k) == v, f"服务端 {k} 上限 = {v}")


def main():
    for fn in (t_caps, t_name_based, t_sanitize, t_auto_build,
               t_battle_uses_sanitized, t_frontend_rules):
        fn()
    print(f"\n通过 {N_OK} / 失败 {N_BAD}")
    return 0 if N_BAD == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
