"""
M2.5 登录同步测试套件（游戏端自给自足版）
──────────────────────────────────────────
覆盖：JWT 自签验证 / 本地注册表 / 主站可选降级 / 科技与倍率 / 端到端 sync
"""
import sys, os, jwt, pytest, sqlite3

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from game.sync.sync_profile import (
    verify_token, issue_token, register_local_user, fetch_local_user,
    fetch_user_profile, do_sync, main_station_available,
    _calc_tier, _calc_atk_multipliers, _calc_unlocked_levels,
    SECRET, DEFAULT_COUNTRY_ID, SYNC_VERSION, _TokenError, _UserNotFound, _NoCountry,
)
from game.db.seed import NATIONAL_TECH, MAIN_COUNTRY_IDS, VASSAL_OF, COUNTRIES

# ── 内存 DB ───────────────────────────────────────────────────

_TEST_SCHEMA = """
CREATE TABLE IF NOT EXISTS game_user_sync (
    user_id PRIMARY KEY, user_code, nickname, role, country_id,
    country_name, country_status, alignment, color_hex,
    country_economy, is_main_country, tier, max_level_overall,
    vassal_of, synced_at, sync_version
);
CREATE TABLE IF NOT EXISTS game_country_tech (
    country_id, category, level, PRIMARY KEY(country_id, category, level)
);
CREATE TABLE IF NOT EXISTS game_tech_addon (
    id PRIMARY KEY, country_id, category, parent_level, addon_idx,
    name, short_desc, effect_type, effect_value, is_global,
    UNIQUE(country_id, category, parent_level, addon_idx)
);
CREATE TABLE IF NOT EXISTS game_atk_multiplier (
    country_id PRIMARY KEY, infantry, tank, naval, air, missile,
    aa, at, general, synced_at
);
CREATE TABLE IF NOT EXISTS game_local_user (
    user_id PRIMARY KEY, user_code, nickname, role, country_id,
    country_status, created_at
);
"""


@pytest.fixture(autouse=True)
def memdb(monkeypatch):
    """
    每次测试：全新共享缓存内存 DB。
    get_game_db 每次返回「新连接」（与生产行为一致），避免被测代码 close() 污染。
    """
    import uuid
    from game import db as dbmod
    import game.sync.sync_profile as sp

    uri = f'file:test_sync_{uuid.uuid4().hex}?mode=memory&cache=shared'

    def _conn():
        c = sqlite3.connect(uri, uri=True)
        c.row_factory = sqlite3.Row
        return c

    anchor = _conn()  # 保活，防止内存库在无连接时被销毁
    anchor.executescript(_TEST_SCHEMA)
    for cid, tech in NATIONAL_TECH.items():
        for cat, levels in tech.items():
            for lv in levels:
                anchor.execute(
                    'INSERT OR IGNORE INTO game_country_tech(country_id,category,level) VALUES(?,?,?)',
                    (cid, cat, lv))
    for cid in COUNTRIES:
        anchor.execute('''
            INSERT OR IGNORE INTO game_atk_multiplier(
                country_id,infantry,tank,naval,air,missile,aa,at,general,synced_at
            ) VALUES(?,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,datetime('now','+8 hours'))
        ''', (cid,))
    anchor.commit()

    # 关键修复：sync_profile 是 `from ..db import get_game_db`，必须单独替换
    monkeypatch.setattr(dbmod, 'get_game_db', lambda readonly=False: _conn())
    monkeypatch.setattr(sp, 'get_game_db', lambda readonly=False: _conn())
    yield anchor
    anchor.close()


@pytest.fixture
def no_main_station(monkeypatch):
    """强制主站不可用，验证纯自给自足路径"""
    import game.sync.sync_profile as sp
    monkeypatch.setattr(sp, 'main_station_available', lambda: False)
    return sp


# ── JWT ───────────────────────────────────────────────────────

class TestJWT:
    def test_invalid_returns_401(self):
        with pytest.raises(_TokenError):
            verify_token("fake.token")

    def test_no_id_fails(self):
        tok = jwt.encode({"nickname": "x"}, SECRET, algorithm="HS256")
        with pytest.raises(ValueError):
            verify_token(tok)

    def test_valid(self):
        tok = jwt.encode({"id": 42, "nickname": "ok"}, SECRET, algorithm="HS256")
        assert verify_token(tok)['id'] == 42

    def test_self_issued_roundtrip(self):
        tok = issue_token(777, "自签用户", country_id=13)
        payload = verify_token(tok)
        assert payload['id'] == 777
        assert payload['country_id'] == 13


# ── 本地注册表（自给自足身份源）────────────────────────────────

class TestLocalRegistry:
    def test_register_then_fetch(self, memdb):
        register_local_user(5001, "U5001", "本地测试", country_id=13)
        d = fetch_local_user(5001)
        assert d['id'] == 5001
        assert d['country_id'] == 13
        assert d['country_name'] == COUNTRIES[13]['name']
        assert d['alignment'] == COUNTRIES[13]['alignment']

    def test_register_is_idempotent(self, memdb):
        register_local_user(5002, "U5002", "甲", country_id=13)
        register_local_user(5002, "U5002", "乙", country_id=14)
        n = memdb.execute('SELECT COUNT(*) FROM game_local_user WHERE user_id=5002').fetchone()[0]
        assert n == 1
        assert fetch_local_user(5002)['nickname'] == '乙'

    def test_register_country_1_rejected(self, memdb):
        with pytest.raises(_NoCountry):
            register_local_user(5003, "U5003", "无国籍", country_id=1)

    def test_fetch_unknown_user(self, memdb):
        with pytest.raises(_UserNotFound):
            fetch_local_user(999999)

    def test_fetch_country_1_rejected(self, memdb):
        memdb.execute(
            "INSERT INTO game_local_user(user_id,user_code,nickname,role,country_id,country_status)"
            " VALUES(5004,'U5004','无国籍','User',1,'Independent')")
        memdb.commit()
        with pytest.raises(_NoCountry):
            fetch_local_user(5004)

    def test_default_country_is_13(self):
        assert DEFAULT_COUNTRY_ID == 13


# ── 主站可选（缺失不影响）────────────────────────────────────

class TestMainStationOptional:
    def test_available_flag_callable(self):
        assert isinstance(main_station_available(), bool)

    def test_profile_works_without_main(self, memdb, no_main_station):
        no_main_station.register_local_user(6001, "U6001", "自给自足", country_id=13)
        p = no_main_station.fetch_user_profile(6001)
        assert p['country_id'] == 13
        assert p['national_tech'] == NATIONAL_TECH.get(13, {})
        assert p['tech_addons'] == []

    def test_profile_unknown_user_without_main(self, memdb, no_main_station):
        with pytest.raises(_UserNotFound):
            no_main_station.fetch_user_profile(888888)

    def test_main_missing_user_falls_back_to_local(self, memdb, monkeypatch):
        """主站存在但查无此人 → 不硬失败，降级到本地注册表（自给自足）"""
        import game.sync.sync_profile as sp

        def _boom(uid):
            raise sp._UserNotFound(f'User {uid} not in main station')

        monkeypatch.setattr(sp, 'main_station_available', lambda: True)
        monkeypatch.setattr(sp, 'fetch_main_user', _boom)
        sp.register_local_user(6100, "U6100", "主站无此人", country_id=14)

        p = sp.fetch_user_profile(6100)
        assert p['country_id'] == 14
        assert p['national_tech'] == NATIONAL_TECH.get(14, {})
        assert p['_source'] == 'game_local'   # 实际走了本地，而非主站

    def test_main_no_country_not_downgraded(self, memdb, monkeypatch):
        """主站明确返回「无国籍」→ 拒绝，不降级本地"""
        import game.sync.sync_profile as sp

        def _no_country(uid):
            raise sp._NoCountry('用户无国籍，禁止进入游戏')

        monkeypatch.setattr(sp, 'main_station_available', lambda: True)
        monkeypatch.setattr(sp, 'fetch_main_user', _no_country)
        sp.register_local_user(6200, "U6200", "本地有国籍", country_id=13)

        with pytest.raises(_NoCountry):
            sp.fetch_user_profile(6200)


# ── 科技 / 倍率 ───────────────────────────────────────────────

class TestTierCalc:
    def test_t1_lv8(self):
        t, _ = _calc_tier({"infantry": [1,2,3,4,5,6,7,8]})
        assert t == 1
    def test_t2_lv4(self):
        t, _ = _calc_tier({"infantry": [1,2,3,4]})
        assert t == 2
    def test_t3_lv2(self):
        t, _ = _calc_tier({"infantry": [1,2]})
        assert t == 3
    def test_t4_lv1(self):
        t, _ = _calc_tier({"infantry": [1]})
        assert t == 4
    def test_t4_empty(self):
        t, _ = _calc_tier({})
        assert t == 4


class TestAtkMultiplier:
    def test_additive(self):
        m = _calc_atk_multipliers([
            {"effect_type":"infantry_bonus","effect_value":10},
            {"effect_type":"infantry_bonus","effect_value":5},
        ], 13)
        assert m['infantry'] == pytest.approx(1.15)

    def test_pct_not_decimal(self):
        m = _calc_atk_multipliers([{"effect_type":"infantry_bonus","effect_value":10}], 13)
        assert m['infantry'] == pytest.approx(1.10)

    def test_baseline(self):
        m = _calc_atk_multipliers([], 13)
        assert all(m[c] == 1.0 for c in m)

    def test_military_rate(self):
        m = _calc_atk_multipliers([{"effect_type":"military_rate","effect_value":20}], 13)
        assert m['general'] == pytest.approx(1.20)

    def test_8_columns(self):
        m = _calc_atk_multipliers([], 13)
        assert set(m) == {'infantry','tank','naval','air','missile','aa','at','general'}


class TestUnlockedLevels:
    def test_maps_12_to_8(self):
        tech = {"infantry":[1,2,3], "heavy_tank":[1,2,3,4], "fighter":[1,2]}
        u = _calc_unlocked_levels(tech)
        assert u['infantry'] == 3
        assert u['tank'] == 4
        assert u['air'] == 2


# ── 游戏端自有附加科技 ────────────────────────────────────────

class TestLocalAddons:
    def test_addon_read_from_local_table(self, memdb, no_main_station):
        memdb.execute('''
            INSERT INTO game_tech_addon(
                id,country_id,category,parent_level,addon_idx,
                name,short_desc,effect_type,effect_value,is_global
            ) VALUES(1,13,'infantry',1,1,'测试附加','','infantry_bonus',10,0)
        ''')
        memdb.commit()
        no_main_station.register_local_user(8001, "U8001", "附加", country_id=13)
        p = no_main_station.fetch_user_profile(8001)
        assert len(p['tech_addons']) == 1
        muls = no_main_station._calc_atk_multipliers(p['tech_addons'], 13)
        assert muls['infantry'] == pytest.approx(1.10)

    def test_addon_scoped_by_country(self, memdb, no_main_station):
        memdb.execute('''
            INSERT INTO game_tech_addon(
                id,country_id,category,parent_level,addon_idx,
                name,short_desc,effect_type,effect_value,is_global
            ) VALUES(2,14,'tank',1,1,'他国附加','','tank_bonus',30,0)
        ''')
        memdb.commit()
        no_main_station.register_local_user(8002, "U8002", "别国", country_id=13)
        p = no_main_station.fetch_user_profile(8002)
        assert p['tech_addons'] == []


# ── 端到端 sync（自给自足）────────────────────────────────────

class TestDoSyncSelfSufficient:
    def test_do_sync_local_end_to_end(self, memdb, no_main_station):
        sp = no_main_station
        sp.register_local_user(7001, "U7001", "端到端", country_id=13)
        tok = sp.issue_token(7001, "端到端", country_id=13)

        r = sp.do_sync(tok)
        assert r['country_id'] == 13
        assert r['country_name'] == COUNTRIES[13]['name']
        assert r['source'] == 'game_local'
        assert r['tier'] == sp._calc_tier(NATIONAL_TECH[13])[0]
        assert r['sync_version'] == SYNC_VERSION

        # 已写入缓存表
        row = memdb.execute('SELECT * FROM game_user_sync WHERE user_id=7001').fetchone()
        assert row is not None
        assert row['country_id'] == 13
        assert row['is_main_country'] == 1

        # 已写入 12 类科技
        n = memdb.execute('SELECT COUNT(*) FROM game_country_tech WHERE country_id=13').fetchone()[0]
        assert n > 0

    def test_do_sync_invalid_token(self, memdb, no_main_station):
        with pytest.raises(_TokenError):
            no_main_station.do_sync("bad.token")

    def test_do_sync_twice_idempotent(self, memdb, no_main_station):
        sp = no_main_station
        sp.register_local_user(7002, "U7002", "重复", country_id=13)
        tok = sp.issue_token(7002, "重复", country_id=13)
        sp.do_sync(tok)
        sp.do_sync(tok)
        n = memdb.execute('SELECT COUNT(*) FROM game_user_sync WHERE user_id=7002').fetchone()[0]
        assert n == 1


# ── 数据一致性 ────────────────────────────────────────────────

class TestVassal:
    def test_no_vassal(self):
        assert VASSAL_OF == {}


class TestMainCountries:
    def test_21_main(self):
        assert len(MAIN_COUNTRY_IDS) == 21
        assert 13 in MAIN_COUNTRY_IDS
        assert 15 in MAIN_COUNTRY_IDS
        assert 20 not in MAIN_COUNTRY_IDS
        assert 1 not in MAIN_COUNTRY_IDS

    def test_21_countries_in_seed(self):
        assert len(COUNTRIES) == 21
        assert 13 in COUNTRIES
        assert 35 in COUNTRIES
        assert 20 not in COUNTRIES
        assert COUNTRIES[29]['name'] == '埃及和冈比亚'


class TestMultiplierTable:
    def test_all_columns_exist(self, memdb):
        memdb.execute("""
            INSERT OR REPLACE INTO game_atk_multiplier(
                country_id,infantry,tank,naval,air,missile,aa,at,general,synced_at
            ) VALUES(13,1.1,1.0,1.0,1.0,1.0,1.0,1.0,1.2,datetime('now','+8 hours'))
        """)
        memdb.commit()
        row = memdb.execute("SELECT * FROM game_atk_multiplier WHERE country_id=13").fetchone()
        assert row['general'] == 1.2
