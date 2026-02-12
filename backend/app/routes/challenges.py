from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime, timedelta
import json

from ..db import db_conn
from ..auth import get_current_user
from ..migrations import ensure_schema
from ..quiz_engine import generate_quiz
from ..gamification import log_xp, evaluate_achievements

router = APIRouter(prefix="/challenges", tags=["challenges"])

class StartChallenge(BaseModel):
    question_count: Optional[int] = None  # override
    difficulty: Optional[int] = None      # 1..3

class CompleteChallenge(BaseModel):
    # optional: can tie to quiz_result_id in future
    quiz_result_id: Optional[int] = None

def _today_str() -> str:
    return date.today().isoformat()

def _resolve_user_id(authorization: Optional[str]) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1

def _pick_challenge(conn, user_level: int, difficulty_override: Optional[int] = None):
    # Map user level -> difficulty 1..3
    diff = difficulty_override if difficulty_override in (1, 2, 3) else (1 if user_level <= 2 else (2 if user_level <= 4 else 3))
    cur = conn.cursor()
    cur.execute("SELECT * FROM daily_challenges WHERE difficulty=? ORDER BY RANDOM() LIMIT 1", (diff,))
    row = cur.fetchone()
    if not row:
        cur.execute("SELECT * FROM daily_challenges ORDER BY difficulty ASC LIMIT 1")
        row = cur.fetchone()
    return dict(row), diff

def _ensure_user_daily(conn, user_id: int, challenge_id: int, today: str):
    cur = conn.cursor()
    cur.execute("SELECT * FROM user_daily_challenges WHERE user_id=? AND date=? LIMIT 1", (user_id, today))
    row = cur.fetchone()
    if row:
        return dict(row)
    cur.execute(
        "INSERT INTO user_daily_challenges (user_id, challenge_id, date, progress, completed) VALUES (?, ?, ?, 0, 0)",
        (user_id, challenge_id, today),
    )
    conn.commit()
    cur.execute("SELECT * FROM user_daily_challenges WHERE id=? LIMIT 1", (cur.lastrowid,))
    return dict(cur.fetchone())

def _ensure_daily_template(conn, user_level: int, diff: int, challenge: dict, today: str) -> int:
    name = f"Daily Challenge {today}"
    cur = conn.cursor()
    cur.execute("SELECT id FROM quiz_templates WHERE name=? LIMIT 1", (name,))
    row = cur.fetchone()
    if row:
        return int(row["id"])

    qcount = int(challenge.get("target_count") or 18)
    # Build source pools
    # Prefer band by level; HSK 7-9 treated as band 6 for now in daily
    band = str(min(max(user_level, 1), 6))
    # random vocab ids from that band
    cur.execute("SELECT id FROM vocabulary WHERE hsk_level=? ORDER BY RANDOM() LIMIT 600", (band,))
    vocab_ids = [int(r["id"]) for r in cur.fetchall()]
    if not vocab_ids:
        cur.execute("SELECT id FROM vocabulary ORDER BY RANDOM() LIMIT 600")
        vocab_ids = [int(r["id"]) for r in cur.fetchall()]

    cur.execute("SELECT id FROM grammar_points WHERE hsk_band=? ORDER BY RANDOM() LIMIT 120", (band,))
    grammar_ids = [int(r["id"]) for r in cur.fetchall()]

    # Mix by difficulty: higher diff -> more grammar + sentence order
    if diff == 1:
        mix = [
            {"type":"meaning_choice","count":6},
            {"type":"pinyin_input","count":3},
            {"type":"listening_choice","count":2},
            {"type":"grammar_choice","count":1},
        ]
    elif diff == 2:
        mix = [
            {"type":"meaning_choice","count":7},
            {"type":"pinyin_input","count":3},
            {"type":"listening_choice","count":3},
            {"type":"grammar_choice","count":3},
            {"type":"sentence_order","count":2},
        ]
    else:
        mix = [
            {"type":"meaning_choice","count":8},
            {"type":"pinyin_input","count":4},
            {"type":"listening_choice","count":4},
            {"type":"grammar_choice","count":6},
            {"type":"sentence_order","count":3},
        ]

    config = {
        "question_count": qcount,
        "source": {"type":"vocab_ids", "vocab_ids": vocab_ids, "grammar_ids": grammar_ids},
        "question_mix": mix,
        "question_type_configs": {
            "grammar_choice": {"mode":"fill_blank", "option_pool":"connectors", "use_story_sentences": True},
            "sentence_order": {"prefer_story_sentences": True}
        },
        "review_ratio": 0.2
    }

    cur.execute(
        """
        INSERT INTO quiz_templates (name, description, quiz_type, question_count, time_limit, hsk_level, category, is_active)
        VALUES (?, ?, 'daily', ?, NULL, ?, 'daily', 1)
        """,
        (name, f"Daily challenge for {today} (diff {diff})", qcount, band),
    )
    tpl_id = int(cur.lastrowid)
    cur.execute(
        "INSERT INTO quiz_template_configs (quiz_template_id, lesson_id, unit_id, config_json) VALUES (?, NULL, NULL, ?)",
        (tpl_id, json.dumps(config, ensure_ascii=False)),
    )
    conn.commit()
    return tpl_id

def _update_streak(conn, user_id: int, today: str):
    cur = conn.cursor()
    # Ensure column exists
    try:
        cur.execute("PRAGMA table_info(users)")
        cols = {r[1] for r in cur.fetchall()}
        if "last_streak_date" not in cols:
            cur.execute("ALTER TABLE users ADD COLUMN last_streak_date TEXT")
    except Exception:
        pass

    cur.execute("SELECT streak_days, last_streak_date FROM users WHERE id=? LIMIT 1", (user_id,))
    row = cur.fetchone()
    streak = int(row["streak_days"] or 0) if row else 0
    last = row["last_streak_date"] if row else None

    if last == today:
        return streak

    yday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    if last == yday:
        streak = streak + 1
    else:
        streak = 1

    cur.execute("UPDATE users SET streak_days=?, last_streak_date=?, last_active=? WHERE id=?",
                (streak, today, datetime.utcnow().isoformat(), user_id))
    conn.commit()
    return streak

@router.get("/today")
def get_today(authorization: Optional[str] = Header(default=None)):
    user_id = _resolve_user_id(authorization)
    today = _today_str()
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT current_level FROM users WHERE id=? LIMIT 1", (user_id,))
        row = cur.fetchone()
        user_level = int(row["current_level"] or 1) if row else 1

        challenge, diff = _pick_challenge(conn, user_level)
        urow = _ensure_user_daily(conn, user_id, int(challenge["id"]), today)

        return {"date": today, "difficulty": diff, "challenge": challenge, "user_daily": urow}

@router.post("/today/quiz/start")
def start_today_quiz(payload: StartChallenge, authorization: Optional[str] = Header(default=None)):
    user_id = _resolve_user_id(authorization)
    today = _today_str()
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT current_level FROM users WHERE id=? LIMIT 1", (user_id,))
        row = cur.fetchone()
        user_level = int(row["current_level"] or 1) if row else 1

        challenge, diff = _pick_challenge(conn, user_level, payload.difficulty)
        _ensure_user_daily(conn, user_id, int(challenge["id"]), today)

        tpl_id = _ensure_daily_template(conn, user_level, diff, challenge, today)
        # Override qcount if asked (rare)
        override_q = int(payload.question_count) if payload.question_count else None

        # read user's SRS mix ratio (default 0.2)
        rr = 0.2
        try:
            cur.execute("SELECT srs_mix_ratio FROM user_settings WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,))
            r = cur.fetchone()
            if r is not None and r["srs_mix_ratio"] is not None:
                rr = float(r["srs_mix_ratio"])
        except Exception:
            rr = 0.2

        out = generate_quiz(conn, scope="lesson", lesson_id=None, unit_id=None, user_id=user_id,
                           quiz_template_id=tpl_id, override_question_count=override_q, review_ratio=rr)
        out["challenge"] = challenge
        out["date"] = today
        out["difficulty"] = diff
        return out

@router.post("/today/complete")
def complete_today(payload: CompleteChallenge, authorization: Optional[str] = Header(default=None)):
    user_id = _resolve_user_id(authorization)
    today = _today_str()
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT * FROM user_daily_challenges WHERE user_id=? AND date=? LIMIT 1", (user_id, today))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="challenge not started")

        if int(row["completed"] or 0) == 1:
            return {"date": today, "completed": True, "streak_days": int(_update_streak(conn, user_id, today))}

        cur.execute("UPDATE user_daily_challenges SET completed=1, completed_at=? WHERE id=?",
                    (datetime.utcnow().isoformat(), int(row["id"])))
        # reward xp
        cur.execute("SELECT dc.xp_reward FROM daily_challenges dc WHERE dc.id=? LIMIT 1", (int(row["challenge_id"]),))
        xp = int((cur.fetchone() or {"xp_reward": 120})["xp_reward"] if cur.fetchone is None else 120)
        # Safe: fetch again correctly
        cur.execute("SELECT xp_reward FROM daily_challenges WHERE id=? LIMIT 1", (int(row["challenge_id"]),))
        r2 = cur.fetchone()
        xp = int(r2["xp_reward"] or 120) if r2 else 120

        cur.execute("UPDATE users SET total_xp = COALESCE(total_xp,0) + ?, last_active=? WHERE id=?",
                    (xp, datetime.utcnow().isoformat(), user_id))
        try:
            log_xp(conn, user_id, xp, source="daily", meta={"date": today, "challenge_id": int(row["challenge_id"])})
        except Exception:
            pass
        conn.commit()

        streak = _update_streak(conn, user_id, today)
        newly_earned = []
        try:
            newly_earned = evaluate_achievements(conn, user_id)
        except Exception:
            newly_earned = []
        conn.commit()
        return {"date": today, "completed": True, "xp_reward": xp, "streak_days": streak, "new_achievements": newly_earned}
