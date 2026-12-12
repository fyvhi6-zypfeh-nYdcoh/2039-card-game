# -*- coding: utf-8 -*-
"""
M4-A 开包引擎：概率 + 保底 + 限购 + 幂等扣款
────────────────────────────────────────────
- 卡池从内存 CARD_POOL（2016 张，21 国全等级常驻）过滤
- main 源 = 本国；all 源 = 全 21 国（2026-09-05 附庸概念移除）
- 幂等：同一 order_id 重复提交只扣款/开包一次
"""
import random
import json
from datetime import datetime, timezone, timedelta

from ..db import get_game_db
from ..db.card_pool import CARD_POOL
from ..db.countries import get_card_countries
from ..economy import INITIAL_BALANCE
from .pack_config import (
    PACK_PROBABILITIES, CARDS_PER_PACK, TIER_BY_ID, VALID_TIER_IDS,
)

TZ_SHANGHAI = timezone(timedelta(hours=8))


class PackLimitError(Exception):
    """限购/余额不足/无效档 等业务错误"""
    def __init__(self, msg, status=403):
        super().__init__(msg)
        self.status = status


def _period_key(period_type: str) -> str:
    now = datetime.now(TZ_SHANGHAI)
    if period_type == 'daily':
        return now.strftime('%Y-%m-%d')
    iso = now.isocalendar()
    return f'{iso.year}-W{iso.week:02d}'


def get_card_pool(tier: dict, user_country_id: int) -> list[dict]:
    """根据 pool_source 从内存卡池过滤"""
    if tier['pool_source'] == 'all':
        return CARD_POOL
    allowed = set(get_card_countries(user_country_id))
    return [c for c in CARD_POOL if c['country_id'] in allowed]


def roll_one(pool: list[dict], level_probs: dict, force_level: int = None) -> dict:
    """单抽：按概率选等级 → 该等级随机一张；force_level 直取该级"""
    if force_level is not None:
        candidates = [c for c in pool if c['level'] == force_level]
        if candidates:
            return random.choice(candidates)
        # 无该等级卡（理论不发生，21 国全开）→ 兜底任意卡
        return random.choice(pool) if pool else None

    levels = list(level_probs.keys())
    weights = list(level_probs.values())
    chosen = random.choices(levels, weights=weights, k=1)[0]
    candidates = [c for c in pool if c['level'] == chosen]
    if not candidates:
        return random.choice(pool) if pool else None
    return random.choice(candidates)


def _get_purchase_count(conn, user_id: int, tier_id: int, period_type: str) -> int:
    row = conn.execute(
        "SELECT count FROM game_pack_purchase "
        "WHERE user_id=? AND tier_id=? AND period_type=? AND period_key=?",
        (user_id, tier_id, period_type, _period_key(period_type)),
    ).fetchone()
    return row["count"] if row else 0


def _get_pity(conn, user_id: int, tier_id: int) -> int:
    row = conn.execute(
        "SELECT pity_count FROM game_pack_pity WHERE user_id=? AND tier_id=?",
        (user_id, tier_id),
    ).fetchone()
    return row["pity_count"] if row else 0


def open_pack(user_id: int, tier_id: int, user_country_id: int,
              order_id: str = None) -> dict:
    """
    核心开包逻辑（单连接事务，原子 + 幂等）：
    1. 幂等检查（order_id 已处理 → 直接返回原结果）
    2. 限购校验（每日 + 每周）
    3. 余额校验 + 扣款
    4. 抽卡（保底：开包前 pity+1 >= guarantee 则本包强制出一张 L8）
    5. 写日志 + 更新限购 + 更新 pity + 写 order 记录
    """
    if tier_id not in VALID_TIER_IDS:
        raise PackLimitError(f'无效档位: {tier_id}', 400)
    tier = TIER_BY_ID[tier_id]

    conn = get_game_db()
    try:
        # 1. 幂等：同 order_id 只处理一次
        if order_id:
            row = conn.execute(
                "SELECT result_json FROM game_pack_order WHERE order_id=?",
                (order_id,),
            ).fetchone()
            if row:
                return json.loads(row["result_json"])

        # 2. 限购校验
        if tier['daily_limit'] > 0:
            bought = _get_purchase_count(conn, user_id, tier_id, 'daily')
            if bought >= tier['daily_limit']:
                raise PackLimitError(
                    f'今日{tier["name"]}已限购（{bought}/{tier["daily_limit"]}）', 403)
        if tier['weekly_limit'] > 0:
            bought_w = _get_purchase_count(conn, user_id, tier_id, 'weekly')
            if bought_w >= tier['weekly_limit']:
                raise PackLimitError(
                    f'本周{tier["name"]}已限购（{bought_w}/{tier["weekly_limit"]}）', 403)

        # 3. 余额校验 + 扣款
        conn.execute(
            "INSERT OR IGNORE INTO game_user_balance(user_id, balance) VALUES(?,?)",
            (user_id, INITIAL_BALANCE),
        )
        bal_row = conn.execute(
            "SELECT balance FROM game_user_balance WHERE user_id=?", (user_id,)
        ).fetchone()
        cur = bal_row["balance"]
        price = tier['price_wuhei']
        if cur < price:
            raise PackLimitError(f'余额不足（{cur} < {price}）', 403)
        new_balance = cur - price
        conn.execute(
            "UPDATE game_user_balance SET balance=?, updated_at=datetime('now','+8 hours') "
            "WHERE user_id=?",
            (new_balance, user_id),
        )

        # 4. 抽卡（保底判定）
        pool = get_card_pool(tier, user_country_id)
        level_probs = PACK_PROBABILITIES[tier_id]
        count = CARDS_PER_PACK[tier_id]
        guarantee = tier['guarantee_count']

        pity_before = _get_pity(conn, user_id, tier_id) if guarantee > 0 else 0
        force_this_pack = guarantee > 0 and (pity_before + 1) >= guarantee

        drawn = []
        for i in range(count):
            force = None
            if force_this_pack and i == 0:
                force = 8  # 保底触发：本包第一张强制 L8
            card = roll_one(pool, level_probs, force)
            if card is not None:
                drawn.append(card)

        has_l8 = any(c['level'] == 8 for c in drawn)

        # 5. 写日志
        cards_json = json.dumps(drawn, ensure_ascii=False)
        conn.execute(
            "INSERT INTO game_pack_open_log(user_id, tier_id, cards_json) VALUES(?,?,?)",
            (user_id, tier_id, cards_json),
        )

        # 更新每日限购
        conn.execute(
            "INSERT INTO game_pack_purchase(user_id,tier_id,period_type,period_key,count) "
            "VALUES(?,?,?,?,1) "
            "ON CONFLICT(user_id,tier_id,period_type,period_key) "
            "DO UPDATE SET count=count+1",
            (user_id, tier_id, 'daily', _period_key('daily')),
        )
        # 更新每周限购
        if tier['weekly_limit'] > 0:
            conn.execute(
                "INSERT INTO game_pack_purchase(user_id,tier_id,period_type,period_key,count) "
                "VALUES(?,?,?,?,1) "
                "ON CONFLICT(user_id,tier_id,period_type,period_key) "
                "DO UPDATE SET count=count+1",
                (user_id, tier_id, 'weekly', _period_key('weekly')),
            )

        # 更新 pity
        if guarantee > 0:
            if has_l8:
                conn.execute(
                    "INSERT INTO game_pack_pity(user_id,tier_id,pity_count,last_pity_at) "
                    "VALUES(?,?,0,datetime('now','+8 hours')) "
                    "ON CONFLICT(user_id,tier_id) "
                    "DO UPDATE SET pity_count=0, last_pity_at=datetime('now','+8 hours')",
                    (user_id, tier_id),
                )
            else:
                conn.execute(
                    "INSERT INTO game_pack_pity(user_id,tier_id,pity_count) VALUES(?,?,1) "
                    "ON CONFLICT(user_id,tier_id) DO UPDATE SET pity_count=pity_count+1",
                    (user_id, tier_id),
                )

        # 组装返回结果
        result = {
            'tier_id': tier_id,
            'tier_name': tier['name'],
            'cards': drawn,
            'new_balance': new_balance,
            'pity': 0 if (guarantee > 0 and has_l8) else (pity_before + 1 if guarantee > 0 else 0),
            'bought_today': _get_purchase_count(conn, user_id, tier_id, 'daily'),
            'bought_this_week': _get_purchase_count(conn, user_id, tier_id, 'weekly'),
        }

        # 写 order 记录（幂等锚点）
        if order_id:
            conn.execute(
                "INSERT OR IGNORE INTO game_pack_order(order_id,user_id,tier_id,result_json) "
                "VALUES(?,?,?,?)",
                (order_id, user_id, tier_id, json.dumps(result, ensure_ascii=False)),
            )

        conn.commit()
        return result
    except PackLimitError:
        conn.rollback()
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_history(user_id: int, limit: int = 20) -> list[dict]:
    conn = get_game_db()
    try:
        rows = conn.execute(
            "SELECT open_id, tier_id, cards_json, opened_at FROM game_pack_open_log "
            "WHERE user_id=? ORDER BY opened_at DESC, open_id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d['cards'] = json.loads(d.pop('cards_json'))
            out.append(d)
        return out
    finally:
        conn.close()
