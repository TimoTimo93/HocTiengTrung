import sqlite3
from typing import Set

def _cols(conn: sqlite3.Connection, table: str) -> Set[str]:
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table})")
    return {r[1] for r in cur.fetchall()}

def ensure_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()

    # Auth tokens
    cur.execute("""
    CREATE TABLE IF NOT EXISTS auth_tokens (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at TEXT,
        last_used_at TEXT
    )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_auth_tokens_user ON auth_tokens(user_id)")

    # user_settings: add srs_mix_ratio if missing
    try:
        cols = _cols(conn, "user_settings")
        if "srs_mix_ratio" not in cols:
            cur.execute("ALTER TABLE user_settings ADD COLUMN srs_mix_ratio REAL DEFAULT 0.2")
    except Exception:
        pass

    # users: add last_streak_date if missing
    try:
        cols = _cols(conn, "users")
        if "last_streak_date" not in cols:
            cur.execute("ALTER TABLE users ADD COLUMN last_streak_date TEXT")
    except Exception:
        pass

    # daily challenges tables (if missing)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS daily_challenges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_name TEXT NOT NULL,
        challenge_type TEXT NOT NULL,
        target_count INTEGER NOT NULL,
        xp_reward INTEGER NOT NULL,
        difficulty INTEGER DEFAULT 1
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_daily_challenges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        challenge_id INTEGER NOT NULL,
        date DATE NOT NULL,
        progress INTEGER DEFAULT 0,
        completed BOOLEAN DEFAULT 0,
        completed_at TIMESTAMP
    )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_user_daily_unique ON user_daily_challenges(user_id, date)")

    # placement attempts
    cur.execute("""
    CREATE TABLE IF NOT EXISTS placement_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        created_at TEXT,
        quiz_result_id INTEGER,
        score INTEGER,
        recommended_hsk_band TEXT,
        detail_json TEXT
    )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_place_user ON placement_attempts(user_id)")

    # Seed default challenge definitions
    try:
        cur.execute("SELECT COUNT(*) AS c FROM daily_challenges")
        c = int(cur.fetchone()[0])
        if c == 0:
            cur.executemany(
                "INSERT INTO daily_challenges (challenge_name, challenge_type, target_count, xp_reward, difficulty) VALUES (?, ?, ?, ?, ?)",
                [
                    ("Daily Warm-up", "mixed", 12, 80, 1),
                    ("Daily Core", "mixed", 18, 120, 2),
                    ("Daily Boss", "mixed", 25, 180, 3),
                ],
            )
    except Exception:
        pass



    # xp_events (for weekly/monthly/yearly leaderboards)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS xp_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        xp INTEGER NOT NULL,
        source TEXT NOT NULL,
        meta_json TEXT
    )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_xp_events_user_time ON xp_events(user_id, created_at)")

    # user_metrics
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_metrics (
        user_id INTEGER PRIMARY KEY,
        total_quizzes INTEGER DEFAULT 0,
        total_answers INTEGER DEFAULT 0,
        srs_answers INTEGER DEFAULT 0,
        domain_correct INTEGER DEFAULT 0,
        last_updated TEXT
    )
    """)

    # achievements
    cur.execute("""
    CREATE TABLE IF NOT EXISTS achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name_vi TEXT NOT NULL,
        description_vi TEXT,
        xp_reward INTEGER DEFAULT 0,
        rule_json TEXT
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_achievements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        achievement_id INTEGER NOT NULL,
        earned_at TEXT NOT NULL,
        claimed BOOLEAN DEFAULT 0,
        claimed_at TEXT
    )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_user_achievement_unique ON user_achievements(user_id, achievement_id)")

    # arena (async duel)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS arena_duels (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        status TEXT NOT NULL, -- open|matched|completed
        mode TEXT NOT NULL,   -- vocab|grammar|mixed
        hsk_band TEXT,
        question_count INTEGER DEFAULT 15,
        config_json TEXT,
        quiz_template_id INTEGER
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS arena_duel_players (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        duel_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        joined_at TEXT NOT NULL,
        score INTEGER DEFAULT 0,
        quiz_result_id INTEGER
    )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_duel_player_unique ON arena_duel_players(duel_id, user_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_duel_players_user ON arena_duel_players(user_id)")

    # arena duel question sets (freeze questions for fairness)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS arena_duel_question_sets (
        duel_id INTEGER PRIMARY KEY,
        questions_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """)


    # quiz_questions: add richer logging columns
    try:
        cols = _cols(conn, "quiz_questions")
        for col, ddl in {
            "question_id": "TEXT",
            "grammar_point_id": "INTEGER",
            "error_type": "TEXT",
            "payload_json": "TEXT",
        }.items():
            if col not in cols:
                cur.execute(f"ALTER TABLE quiz_questions ADD COLUMN {col} {ddl}")
    except Exception:
        pass



    

    # lesson_conversations (map dialogues to lessons)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS lesson_conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lesson_id INTEGER NOT NULL,
        conversation_id INTEGER NOT NULL,
        position INTEGER DEFAULT 1
    )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_lc_lesson_conv ON lesson_conversations(lesson_id, conversation_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_lc_lesson ON lesson_conversations(lesson_id)")
    try:
        cur.execute("CREATE INDEX IF NOT EXISTS idx_dl_conv_order ON dialog_lines(conversation_id, line_order)")
    except Exception:
        pass

# user_favorites (saved words)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_favorites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        vocabulary_id INTEGER NOT NULL,
        created_at TEXT
    )
    """)
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_fav_user_vocab ON user_favorites(user_id, vocabulary_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fav_user_time ON user_favorites(user_id, created_at)")


    conn.commit()

    # arena_duels: add config_json / quiz_template_id if missing
    try:
        cols = _cols(conn, "arena_duels")
        if "config_json" not in cols:
            cur.execute("ALTER TABLE arena_duels ADD COLUMN config_json TEXT")
        if "quiz_template_id" not in cols:
            cur.execute("ALTER TABLE arena_duels ADD COLUMN quiz_template_id INTEGER")
    except Exception:
        pass

    # Seed achievements
    try:
        cur.execute("SELECT COUNT(*) FROM achievements")
        c = int(cur.fetchone()[0])
        if c == 0:
            cur.executemany(
                "INSERT INTO achievements (code, name_vi, description_vi, xp_reward, rule_json) VALUES (?, ?, ?, ?, ?)",
                [
                    ("FIRST_QUIZ", "Bước đầu tiên", "Hoàn thành bài quiz đầu tiên.", 50, '{"type":"first_quiz"}'),
                    ("STREAK_3", "Chuỗi 3 ngày", "Giữ streak 3 ngày liên tiếp.", 120, '{"type":"streak_days","min":3}'),
                    ("STREAK_7", "Chuỗi 7 ngày", "Giữ streak 7 ngày liên tiếp.", 300, '{"type":"streak_days","min":7}'),
                    ("SRS_50", "Ôn tập chăm chỉ", "Ôn SRS tổng cộng 50 câu.", 200, '{"type":"srs_answer_count","min":50}'),
                    ("DOMAIN_100", "Chuyên ngành mạnh", "Làm đúng 100 câu trong luyện chuyên ngành.", 250, '{"type":"domain_correct","min":100}'),
                ],
            )
    except Exception:
        pass


    # Performance indexes (safe to run many times)
    try:
        cur.execute("CREATE INDEX IF NOT EXISTS idx_uep_user_vocab ON user_error_profile(user_id, vocabulary_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_uep_user_grammar ON user_error_profile(user_id, grammar_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_srs_user_next ON user_vocabulary_srs(user_id, next_review_date)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_quiz_results_user_created ON quiz_results(user_id, created_at)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_xp_events_user_created ON xp_events(user_id, created_at)")
    except Exception:
        pass
