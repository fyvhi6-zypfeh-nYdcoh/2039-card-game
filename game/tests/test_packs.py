# -*- coding: utf-8 -*-
"""
M4-A 卡包分级测试套件（≥14 例）
────────────────────────────────
覆盖：6 档配置 / 扣款 / 幂等 / 每日+每周限购 / 概率分布 /
保底（L5 20包、L6 100%L8）/ 历史上限 / 主国+附庸卡池 / 全21国卡池 /
余额不足 403 / 无效档 400
"""
import sys, os, pytest, sqlite3, random, json

WS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, WS)

from game.pack.pack_config import (
    PACK_TIERS, PACK_PROBABILITIES, CARDS_PER_PACK, TIER_BY_ID, VALID_TIER_IDS,
)
from game.pack import pack_opener
from game.pack.pack_opener import (
    open_pack, get_history, roll_one, get_card_pool, PackLimitError,
    _period_key,
)
from game.db.card_pool import CARD_POOL, CARD_INDEX
from game.db.countries import (
    get_card_countries, MAIN_COUNTRY_IDS, VASSAL_OF, ALL_COUNTRY_IDS,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS game_pack_tier (
    tier_id INTEGER PRIMARY KEY, name TEXT, price_wuhei INTEGER,
    daily_limit INTEGER, weekly_limit INTEGER DEFAULT 0,
    guarantee_count INTEGER DEFAULT 0, pool_source TEXT DEFAULT 'main',
    enabled INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS game_pack_probability (
    tier_id INTEGER, card_level INTEGER, probability INTEGER,
    PRIMARY KEY (tier_id, card_level)
);
CREATE TABLE IF NOT EXISTS game_pack_open_log (
    open_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, tier_id INTEGER,
    cards_json TEXT, opened_at TEXT DEFAULT (datetime('now','+8 hours'))
);
CREATE TABLE IF NOT EXISTS game_pack_purchase (
    user_id INTEGER, tier_id INTEGER, period_type TEXT, period_key TEXT,
    count INTEGER DEFAULT 0,
    PRIMARY KEY (user_id, tier_id, period_type, period_key)
);
CREATE TABLE IF NOT EXISTS game_pack_pity (
    user_id INTEGER, tier_id INTEGER, pity_count INTEGER DEFAULT 0,
    last_pity_at TEXT, PRIMARY KEY (user_id, tier_id)
);
CREATE TABLE IF NOT EXISTS game_user_balance (
    user_id INTEGER PRIMARY KEY, balance INTEGER DEFAULT 100000000000,
    updated_at TEXT DEFAULT (datetime('now','+8 hours'))
);
CREATE TABLE IF NOT EXISTS game_pack_order (
    order_id TEXT PRIMARY KEY, user_id INTEGER, tier_id INTEGER,
    result_json TEXT, created_at TEXT DEFAULT (datetime('now','+8 hours'))
);
"""


@pytest.fixture(autouse=True)
def _db(monkeypatch, request):
    """每次测试：独立共享内存 DB，get_game_db 每次返回新连接（避免 close 污染）"""
    name = 'packs_' + request.node.nodeid.replace('/', '_').replace(':', '_').replace('.', '_')
    uri = f'file:{name}?mode=memory&cache=shared'
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    conn.commit()

    def _new():
        c = sqlite3.connect(uri, uri=True)
        c.row_factory = sqlite3.Row
        return c

    monkeypatch.setattr(pack_opener, 'get_game_db', _new)
    yield conn
    conn.close()


# ═══════════════════ 配置 ═══════════════════

class TestConfig:
    def test_six_tiers(self):
        assert len(PACK_TIERS) == 6
        assert set(TIER_BY_ID) == {1, 2, 3, 4, 5, 6}

    def test_prices(self):
        assert TIER_BY_ID[1]['price_wuhei'] == 500_000
        assert TIER_BY_ID[6]['price_wuhei'] == 20_000_000

    def test_cards_per_pack(self):
        assert CARDS_PER_PACK == {1: 5, 2: 5, 3: 5, 4: 4, 5: 3, 6: 1}

    def test_probability_sums_100(self):
        for tid, probs in PACK_PROBABILITIES.items():
            assert sum(probs.values()) == 100, f"tier {tid} probs sum != 100"


# ═══════════════════ 卡池范围 ═══════════════════

class TestCardPoolScope:
    def test_main_country_scope(self):
        # 2026-09-05 起全部主国，无附庸；L1-L4 卡池 = 本国 only
        s = get_card_countries(13)
        assert s == [13]

    def test_vassal_scope_uses_lord(self):
        # 葡萄牙 15 现为独立主国，范围 = 自己
        s = get_card_countries(15)
        assert s == [15]

    def test_all_pool_is_21_countries(self):
        tier = TIER_BY_ID[5]  # pool_source = all
        pool = get_card_pool(tier, 13)
        cids = {c['country_id'] for c in pool}
        assert cids == ALL_COUNTRY_IDS

    def test_main_pool_no_foreign(self):
        tier = TIER_BY_ID[1]  # pool_source = main
        pool = get_card_pool(tier, 13)
        cids = {c['country_id'] for c in pool}
        assert cids <= set(get_card_countries(13))

    def test_21_countries_no_id20(self):
        assert 20 not in ALL_COUNTRY_IDS
        assert len(ALL_COUNTRY_IDS) == 21

    def test_vassal_29_maps_to_18(self):
        assert VASSAL_OF == {}  # 2026-09-05 起无附庸


# ═══════════════════ 扣款 & 余额 ═══════════════════

class TestDeduct:
    def test_buy_deducts_balance(self, _db):
        result = open_pack(100, 1, 13)
        assert result['new_balance'] == 100_000_000_000 - 500_000
        assert len(result['cards']) == 5

    def test_insufficient_balance(self, _db):
        _db.execute(
            "INSERT OR REPLACE INTO game_user_balance(user_id,balance) VALUES(100,100)")
        _db.commit()
        with pytest.raises(PackLimitError) as e:
            open_pack(100, 1, 13)
        assert e.value.status == 403

    def test_idempotent_order(self, _db):
        r1 = open_pack(100, 1, 13, order_id='order-abc')
        r2 = open_pack(100, 1, 13, order_id='order-abc')
        # 第二次返回原结果，余额不再扣
        assert r1['new_balance'] == r2['new_balance']
        bal = _db.execute("SELECT balance FROM game_user_balance WHERE user_id=100").fetchone()
        assert bal['balance'] == 100_000_000_000 - 500_000


# ═══════════════════ 限购 ═══════════════════

class TestLimits:
    def test_daily_limit_L6(self, _db):
        # L6 每日限 1
        open_pack(100, 6, 13)
        with pytest.raises(PackLimitError) as e:
            open_pack(100, 6, 13)
        assert e.value.status == 403

    def test_daily_limit_L1(self, _db):
        # L1 每日限 10
        for _ in range(10):
            open_pack(100, 1, 13)
        with pytest.raises(PackLimitError):
            open_pack(100, 1, 13)

    def test_weekly_limit_L6(self, _db):
        # L6 每周限 7 —— 先清每日限制（用不同 day 模拟）
        # 直接操作 purchase 表注入 weekly count=7
        _db.execute(
            "INSERT INTO game_pack_purchase(user_id,tier_id,period_type,period_key,count) "
            "VALUES(100,6,'weekly',?,7)",
            (_period_key('weekly'),))
        _db.commit()
        with pytest.raises(PackLimitError) as e:
            open_pack(100, 6, 13)
        assert e.value.status == 403

    def test_purchase_increments_count(self, _db):
        open_pack(100, 1, 13)
        row = _db.execute(
            "SELECT count FROM game_pack_purchase WHERE user_id=100 AND tier_id=1 "
            "AND period_type='daily'").fetchone()
        assert row['count'] == 1


# ═══════════════════ 保底 ═══════════════════

class TestPity:
    def test_ultimate_L6_always_L8(self, _db):
        # L6 概率 {8:100}，每包必出 L8（L6 每日限 1，故单次验证）
        result = open_pack(100, 6, 13)
        assert len(result['cards']) == 1
        assert all(c['level'] == 8 for c in result['cards'])

    def test_epic_L5_pity_20_forces_L8(self, _db):
        # 注入 pity=19（连续 19 包未出 L8），第 20 包 force L8
        _db.execute(
            "INSERT INTO game_pack_pity(user_id,tier_id,pity_count) VALUES(100,5,19)")
        _db.commit()
        result = open_pack(100, 5, 13, order_id='pity-test')
        assert any(c['level'] == 8 for c in result['cards'])
        # pity 重置为 0
        row = _db.execute(
            "SELECT pity_count FROM game_pack_pity WHERE user_id=100 AND tier_id=5").fetchone()
        assert row['pity_count'] == 0

    def test_pity_increments_when_no_L8(self, _db):
        # L5 概率含 L8，seed 控制不出 L8 → pity 递增
        random.seed(1)
        # 用 L2 包（无保底，不会 force），验证普通流程不触发保底
        # 这里测 L5：强制 roll 不出 L8 的场景用 monkeypatch roll_one
        orig = pack_opener.roll_one
        def fake_roll(pool, probs, force=None):
            if force is not None:
                return orig(pool, probs, force)
            # 强制只返回 L6（非 L8）
            c6 = [c for c in pool if c['level'] == 6]
            return c6[0]
        import game.pack.pack_opener as po
        po.roll_one = fake_roll
        try:
            open_pack(100, 5, 13, order_id='pity-inc')
            row = _db.execute(
                "SELECT pity_count FROM game_pack_pity WHERE user_id=100 AND tier_id=5").fetchone()
            assert row['pity_count'] == 1
        finally:
            po.roll_one = orig


# ═══════════════════ 概率分布 ═══════════════════

class TestProbability:
    def test_L1_distribution(self, _db):
        random.seed(42)
        tier = TIER_BY_ID[1]
        pool = get_card_pool(tier, 13)
        probs = PACK_PROBABILITIES[1]
        n = 10000
        from collections import Counter
        cnt = Counter()
        for _ in range(n):
            c = roll_one(pool, probs)
            cnt[c['level']] += 1
        assert abs(cnt[1] / n - 0.60) < 0.025
        assert abs(cnt[2] / n - 0.40) < 0.025


# ═══════════════════ 历史 ═══════════════════

class TestHistory:
    def test_history_cap_20(self, _db):
        # 直接注入 25 条开包记录，验证 history 只返回最近 20 条
        for i in range(25):
            _db.execute(
                "INSERT INTO game_pack_open_log(user_id,tier_id,cards_json,opened_at) "
                "VALUES(100,1,?,datetime('now','+8 hours'))",
                (json.dumps([{'level': 1}]),))
        _db.commit()
        h = get_history(100, 20)
        assert len(h) == 20
        assert isinstance(h[0]['cards'], list)


# ═══════════════════ 错误码 ═══════════════════

class TestErrors:
    def test_invalid_tier_400(self, _db):
        with pytest.raises(PackLimitError) as e:
            open_pack(100, 99, 13)
        assert e.value.status == 400
