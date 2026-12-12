# -*- coding: utf-8 -*-
"""
2039 v2 新手任务（3天）与预设卡组奖励
=====================================
· 新玩家依次完成 3 个任务（每天一个的概念）：
    Day 1：完成 1 场对战
    Day 2：赢得 1 场对战
    Day 3：开启 1 个卡包
· 3 个任务全部完成后，可任选 1 套预设卡组领取
· 领取卡组 = 卡组里的每一张卡都加入收藏（各 1 张）
· 领取后新手任务彻底结束（done=True），不再显示
"""
import os
import json
from collections import Counter

from . import rules as R

# game/core/newbie.py → 上三级到项目根，再进 data/
STARTER_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "starter_decks.json")

TASKS = [
    {"day": 1, "key": "play", "title": "初上战场",
     "desc": "完成 1 场对战（胜负皆可）", "goal": 1},
    {"day": 2, "key": "win", "title": "首战告捷",
     "desc": "赢得 1 场对战", "goal": 1},
    {"day": 3, "key": "pack", "title": "补充装备",
     "desc": "开启 1 个卡包", "goal": 1},
]


def load_starters() -> list:
    with open(STARTER_FILE, encoding="utf-8") as f:
        return json.load(f)


def new_state() -> dict:
    return {"step": 0, "progress": 0, "done": False, "claimed": None}


def _state(profile) -> dict:
    s = getattr(profile, "newbie", None)
    if not isinstance(s, dict):
        s = new_state()
        profile.newbie = s
    # 兼容旧字段缺失
    s.setdefault("step", 0)
    s.setdefault("progress", 0)
    s.setdefault("done", False)
    s.setdefault("claimed", None)
    return s


def status(profile) -> dict:
    """新手任务当前状态（给前端展示）"""
    s = _state(profile)
    starters = load_starters()
    out = {
        "done": bool(s["done"]),
        "step": s["step"],
        "progress": s["progress"],
        "claimed": s["claimed"],
        "tasks": [],
        "starters": [
            {"key": d["key"], "name": d["name"], "style": d["style"],
             "desc": d["desc"], "main": d["main"],
             "cards": len(d["deck"]["cards"])}
            for d in starters
        ],
    }
    for i, t in enumerate(TASKS):
        if i < s["step"]:
            state = "done"
        elif i == s["step"] and not s["done"]:
            state = "active"
        else:
            state = "locked"
        out["tasks"].append({**t, "state": state})
    if s["step"] >= len(TASKS) and not s["done"]:
        out["ready"] = True       # 可以领取预设卡组
    else:
        out["ready"] = False
    return out


def _advance(profile, s):
    """推进当前任务进度；达成则进入下一步"""
    if s["done"] or s["step"] >= len(TASKS):
        return
    t = TASKS[s["step"]]
    s["progress"] += 1
    if s["progress"] >= t["goal"]:
        s["step"] += 1
        s["progress"] = 0


def on_battle_end(profile, won: bool):
    """一场对战结束：Day1 计入任意对战，Day2 计入胜利"""
    s = _state(profile)
    if s["done"]:
        return
    if s["step"] == 0:                 # Day1：完成任意对战
        _advance(profile, s)
    elif s["step"] == 1 and won:       # Day2：赢一场
        _advance(profile, s)


def on_pack_open(profile):
    """开了一个卡包：Day3"""
    s = _state(profile)
    if s["done"] or s["step"] != 2:
        return
    _advance(profile, s)


def claim(profile, key: str, pool: dict) -> dict:
    """领取预设卡组：把卡组里每一张卡加入收藏，各 1 张；之后新手任务结束"""
    s = _state(profile)
    if s["done"]:
        return {"ok": False, "msg": "新手任务已完成，无法重复领取"}
    if s["step"] < len(TASKS):
        return {"ok": False, "msg": "请先完成全部 3 天新手任务"}
    starters = {d["key"]: d for d in load_starters()}
    d = starters.get(key)
    if not d:
        return {"ok": False, "msg": "没有这套预设卡组"}
    # 卡组里每张卡各给 1 张（按 id 计数，重复卡按重复次数给）
    counts = Counter(d["deck"]["cards"])
    added = []
    for cid, n in counts.items():
        if cid not in pool:
            continue
        for _ in range(n):
            profile.add_card(cid, pool)
        added.append({"id": cid, "name": pool[cid]["name"], "n": n})
    s["claimed"] = key
    s["done"] = True
    return {"ok": True, "key": key, "name": d["name"],
            "cards": sum(counts.values()), "added": added,
            "msg": f"已获得预设卡组「{d['name']}」的全部 {sum(counts.values())} 张卡"}
