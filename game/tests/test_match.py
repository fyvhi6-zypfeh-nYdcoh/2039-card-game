"""M3-D 跨阵营匹配 + 段位结算 + 排行榜测试套件 (15 例)"""
import sys, os, pytest, sqlite3, tempfile

HERE_DIR = os.path.dirname(os.path.abspath(__file__))
WS       = os.path.dirname(os.path.dirname(os.path.dirname(HERE_DIR)))
sys.path.insert(0, WS)

from game.match.matcher import (
    enter_queue, poll_match, find_opponent, find_cross_alignment,
    RANK_DIFF_INITIAL, RANK_DIFF_RELAXED, QUEUE_TIMEOUT_S,
)
from game.match.matcher import PermissionError as MatcherPermissionError
from game.match.rank import (
    apply_match_result, get_leaderboard, calc_delta, tier_for_score,
    WIN_DELTA, LOSS_DELTA, SURRENDER_DELTA, STREAK_BONUS_MAX, DECLINE_FLOOR,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS game_user_sync (
    user_id INTEGER PRIMARY KEY, user_code TEXT, nickname TEXT, role TEXT DEFAULT 'User',
    country_id INTEGER, country_name TEXT, country_status TEXT, alignment TEXT,
    color_hex TEXT, country_economy INTEGER DEFAULT 0, is_main_country INTEGER DEFAULT 0,
    tier INTEGER DEFAULT 4, max_level_overall INTEGER DEFAULT 0, vassal_of INTEGER,
    synced_at TEXT DEFAULT (datetime('now','+8 hours')), sync_version INTEGER DEFAULT 3
);
CREATE TABLE IF NOT EXISTS game_user_rank (
    user_id INTEGER PRIMARY KEY, rank_tier INTEGER DEFAULT 1, rank_score INTEGER DEFAULT 1000,
    wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0, surrenders INTEGER DEFAULT 0,
    streak INTEGER DEFAULT 0, updated_at TEXT DEFAULT (datetime('now','+8 hours'))
);
CREATE TABLE IF NOT EXISTS game_match_queue (
    user_id INTEGER PRIMARY KEY, enqueued_at TEXT DEFAULT (datetime('now','+8 hours')),
    rank_score INTEGER, alignment TEXT, is_bot INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS game_match_record (
    match_id INTEGER PRIMARY KEY AUTOINCREMENT, player_a INTEGER, player_b INTEGER,
    alignment_a TEXT, alignment_b TEXT, winner_side TEXT, duration_turns INTEGER,
    started_at TEXT DEFAULT (datetime('now','+8 hours')), ended_at TEXT,
    surrender_a INTEGER DEFAULT 0, surrender_b INTEGER DEFAULT 0
);
CREATE VIEW IF NOT EXISTS game_leaderboard AS
    SELECT us.nickname, us.country_name, us.alignment, us.color_hex,
           rk.rank_tier, rk.rank_score, rk.wins, rk.losses, rk.surrenders,
           ROUND(CAST(rk.wins AS REAL)/NULLIF(rk.wins+losses,0),3) AS win_rate
    FROM game_user_rank rk JOIN game_user_sync us ON us.user_id=rk.user_id
    WHERE us.country_id!=1 ORDER BY rk.rank_score DESC, rk.wins DESC;
"""

SEED_USERS = [
    (10, 'covenant', '协约A', 1100, 13, '白迁', '#0000ff'),
    (11, 'covenant', '协约B', 1050, 14, '协2', '#0000cc'),
    (20, 'alliance', '同盟A', 1200, 15, '同A', '#cc0000'),
    (30, 'neutral',  '中立A', 1300, 16, '中A', '#00cc00'),
    (31, 'neutral',  '中立B', 1280, 17, '中B', '#00aa00'),
    (21, 'alliance', '同盟B', 1250, 18, '同B', '#cc0044'),
]


def _seed(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    for uid, align, nick, score, cid, cname, color in SEED_USERS:
        conn.execute('INSERT INTO game_user_sync(user_id,alignment,nickname,country_id,country_name,color_hex) VALUES(?,?,?,?,?,?)',
                     (uid, align, nick, cid, cname, color))
        conn.execute('INSERT INTO game_user_rank(user_id,rank_score,rank_tier) VALUES(?,?,?)',
                     (uid, score, tier_for_score(score)[0]))
    conn.commit()
    conn.close()


@pytest.fixture
def game_db_path(monkeypatch, tmp_path):
    """注入 GAME_DB → temp file，同时 re-import matcher + rank 使它们拿到新 db"""
    db_path = str(tmp_path / 'game.db')
    _seed(db_path)
    monkeypatch.setattr('game.db.GAME_DB', db_path)
    # re-import matcher/rank 使其 `get_game_db` 指向新路径
    import game.db
    monkeypatch.setattr('game.db.get_game_db', lambda: _conn(db_path))
    # patch matcher + rank 内部引用
    import game.match.matcher as _m
    import game.match.rank as _r
    monkeypatch.setattr(_m, 'get_game_db', lambda: _conn(db_path))
    monkeypatch.setattr(_r, 'get_game_db', lambda: _conn(db_path))
    return db_path


def _conn(path):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    return c


# ═══════════════════ 测试用例 ═══════════════════

class TestEnterQueue:
    def test_enter_queue_new(self, game_db_path):
        result = enter_queue(10)
        assert result['status'] == 'queued'
        assert result['queue_size'] == 1

    def test_enter_queue_idempotent(self, game_db_path):
        enter_queue(10)
        result = enter_queue(10)
        assert result['status'] == 'queued'
        c = _conn(game_db_path)
        row = c.execute('SELECT COUNT(*) AS c FROM game_match_queue WHERE user_id=10').fetchone()
        c.close()
        assert row['c'] == 1

    def test_no_country_rejected(self, game_db_path):
        c = _conn(game_db_path)
        c.execute("UPDATE game_user_sync SET country_id=1 WHERE user_id=10")
        c.commit()
        c.close()
        with pytest.raises(MatcherPermissionError):
            enter_queue(10)


class TestMatch:
    def test_same_alignment_within_200(self, game_db_path):
        enter_queue(10)
        enter_queue(11)
        result = poll_match(10)
        assert result['status'] == 'matched'
        assert result['opponent_user_id'] == 11

    def test_same_alignment_blocked_outside_200(self, game_db_path):
        c = _conn(game_db_path)
        c.execute("UPDATE game_user_rank SET rank_score=800 WHERE user_id=11")
        c.execute("DELETE FROM game_match_queue")
        c.commit()
        c.close()
        enter_queue(10)
        enter_queue(11)
        result = poll_match(10)
        assert result['status'] == 'searching'

    def test_cross_alignment_blocked_non_neutral(self, game_db_path):
        enter_queue(10)  # covenant 1100
        enter_queue(20)  # alliance 1200
        result = poll_match(10)
        assert result['status'] == 'searching'

    def test_neutral_can_match_neutral(self, game_db_path):
        enter_queue(30)  # neutral 1300
        enter_queue(31)  # neutral 1280
        result = poll_match(30)
        assert result['status'] == 'matched'

    def test_match_clears_both_from_queue(self, game_db_path):
        enter_queue(10)
        enter_queue(11)
        poll_match(10)
        c = _conn(game_db_path)
        count = c.execute('SELECT COUNT(*) AS c FROM game_match_queue WHERE user_id IN (10,11)').fetchone()['c']
        c.close()
        assert count == 0


class TestRank:
    def test_rank_win_adds_30(self, game_db_path):
        result = apply_match_result(10, 'A', 'A')
        assert result['delta'] == WIN_DELTA
        assert result['new_score'] == 1100 + WIN_DELTA

    def test_rank_loss_subtracts_15(self, game_db_path):
        result = apply_match_result(10, 'B', 'A')
        assert result['delta'] == LOSS_DELTA
        assert result['new_score'] == 1100 + LOSS_DELTA

    def test_rank_surrender_subtracts_25(self, game_db_path):
        result = apply_match_result(10, 'A', 'B', surrender=True)
        assert result['delta'] == SURRENDER_DELTA

    def test_streak_bonus_3_wins(self, game_db_path):
        c = _conn(game_db_path)
        c.execute("UPDATE game_user_rank SET streak=2, rank_score=1000 WHERE user_id=10")
        c.commit()
        c.close()
        result = apply_match_result(10, 'A', 'A')
        assert result['delta'] == WIN_DELTA + 5

    def test_decline_protection_1800(self, game_db_path):
        c = _conn(game_db_path)
        c.execute("UPDATE game_user_rank SET rank_score=1900, rank_tier=6 WHERE user_id=10")
        c.commit()
        c.close()
        result = apply_match_result(10, 'B', 'A')
        assert result['new_score'] == 1885


class TestLeaderboard:
    def test_leaderboard_excludes_country_1(self, game_db_path):
        c = _conn(game_db_path)
        c.execute("INSERT INTO game_user_sync(user_id,alignment,nickname,country_id,country_name,color_hex) VALUES(99,'neutral','admin',1,'无','#000')")
        c.execute("INSERT INTO game_user_rank(user_id,rank_score) VALUES(99,2000)")
        c.commit()
        c.close()
        board = get_leaderboard()
        nicks = [r['nickname'] for r in board]
        assert 'admin' not in nicks

    def test_leaderboard_filter_by_alignment(self, game_db_path):
        board = get_leaderboard(alignment='covenant', limit=10)
        for r in board:
            assert r['alignment'] == 'covenant'
