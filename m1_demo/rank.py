"""
rank.py — 段位分 & 升降级系统（M1 规格：新兵 / 尉官 两档）

依据 M1 核心循环开发文档：
    新兵   [0, 999]     胜 +20 / 负 -10
    尉官   [1000, 1999] 胜 +22 / 负 -11
    尉官扣分后 < 1000 → 自动降级新兵（分数取绝对值下限 0）
"""

from dataclasses import dataclass
from typing import Optional

RANK_TABLE: list[dict] = [
    {"name": "新兵", "min": 0,    "max": 999,  "win": 20, "lose": 10},
    {"name": "尉官", "min": 1000, "max": 1999, "win": 22, "lose": 11},
]


def _rank_of(score: int) -> dict:
    """根据分数定位当前段位（超出上限按最高段位处理）"""
    for r in RANK_TABLE:
        if r["min"] <= score <= r["max"]:
            return r
    return RANK_TABLE[-1]


def score_to_label(score: int) -> str:
    return _rank_of(score)["name"]


def apply_battle_result(score: int, won: bool) -> tuple[int, Optional[str]]:
    """
    结算战斗后分数。返回 (新分数, 升降级提示|None)。
    - 尉官输了且掉到 < 1000 → 降级为新兵
    - 新兵分数不低于 0
    """
    cur = _rank_of(score)
    delta = cur["win"] if won else -cur["lose"]
    new_score = max(0, score + delta)

    msg: Optional[str] = None
    if not won and score >= 1000 and new_score < 1000:
        msg = "降级为新兵"
    return new_score, msg


@dataclass
class RankInfo:
    score: int
    label: str
    win_pts: int
    lose_pts: int
    next_threshold: Optional[int]


def get_rank_info(score: int) -> RankInfo:
    """返回某分数下的段位详情（供 UI 展示）"""
    cur = _rank_of(score)
    idx = RANK_TABLE.index(cur)
    next_threshold = RANK_TABLE[idx + 1]["min"] if idx + 1 < len(RANK_TABLE) else None
    return RankInfo(
        score=score,
        label=cur["name"],
        win_pts=cur["win"],
        lose_pts=cur["lose"],
        next_threshold=next_threshold,
    )
