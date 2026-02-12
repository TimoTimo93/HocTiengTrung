from fastapi import APIRouter, Header
from typing import Optional, Dict, Any, List
from datetime import date, datetime

from ..db import db_conn
from ..auth import get_current_user
from ..utils import rows_to_dicts
from ..migrations import ensure_schema

router = APIRouter(prefix="/coach", tags=["coach"])

def _uid(authorization: Optional[str]) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1

@router.get("/me")
def coach_me(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    today = date.today().isoformat()

    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()

        cur.execute("SELECT id, username, full_name, total_xp, streak_days, current_level FROM users WHERE id=? LIMIT 1", (user_id,))
        user = dict(cur.fetchone() or {"id": user_id, "total_xp": 0, "streak_days": 0, "current_level": 1})

        # Goal (active)
        goal = None
        try:
            cur.execute("""
                SELECT id, target_hsk_band, target_date, pace_words_per_day, pace_lessons_per_week, focus_domains, active
                FROM user_goals
                WHERE user_id=? AND active=1
                ORDER BY id DESC
                LIMIT 1
            """, (user_id,))
            row = cur.fetchone()
            if row:
                goal = dict(row)
        except Exception:
            goal = None

        # Today's schedule row (if exists). If missing: auto-generate from goal.
        schedule = None
        try:
            cur.execute("""
                SELECT id, date, planned_words, planned_lessons, planned_review_items,
                       completed_words, completed_lessons, completed_review_items
                FROM user_schedule
                WHERE user_id=? AND date=?
                LIMIT 1
            """, (user_id, today))
            row = cur.fetchone()
            if row:
                schedule = dict(row)
            else:
                planned_words = int((goal or {}).get("pace_words_per_day") or 20)
                planned_lessons = max(0, int(round(((goal or {}).get("pace_lessons_per_week") or 7) / 7.0)))
                planned_review = 20
                cur.execute("""
                    INSERT INTO user_schedule(user_id, date, planned_words, planned_lessons, planned_review_items,
                                              completed_words, completed_lessons, completed_review_items)
                    VALUES(?,?,?,?,?,?,?,?)
                """, (user_id, today, planned_words, planned_lessons, planned_review, 0, 0, 0))
                conn.commit()
                cur.execute("""
                    SELECT id, date, planned_words, planned_lessons, planned_review_items,
                           completed_words, completed_lessons, completed_review_items
                    FROM user_schedule
                    WHERE user_id=? AND date=?
                    LIMIT 1
                """, (user_id, today))
                schedule = dict(cur.fetchone())
        except Exception:
            schedule = None

        # Due SRS count + items
        cur.execute("""
            SELECT COUNT(*) AS c
            FROM user_vocabulary_srs
            WHERE user_id=? AND (next_review_date IS NULL OR date(next_review_date) <= date('now'))
        """, (user_id,))
        due_count = int((cur.fetchone() or {"c": 0})["c"])

        cur.execute("""
            SELECT s.vocabulary_id, s.next_review_date, s.stage, s.total_reviews, s.correct_reviews,
                   v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.word_type, v.audio_url, v.hsk_level, v.hsk_band
            FROM user_vocabulary_srs s
            JOIN vocabulary v ON v.id=s.vocabulary_id
            WHERE s.user_id=? AND (s.next_review_date IS NULL OR date(s.next_review_date) <= date('now'))
            ORDER BY
              CASE WHEN s.next_review_date IS NULL THEN 0 ELSE 1 END,
              s.next_review_date ASC, s.total_reviews ASC
            LIMIT 20
        """, (user_id,))
        due_items = rows_to_dicts(cur.fetchall())

        # Weak vocab
        weak_vocab: List[Dict[str, Any]] = []
        try:
            cur.execute("""
                SELECT uep.vocabulary_id AS vocabulary_id, COUNT(*) AS c,
                       v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.hsk_level, v.hsk_band
                FROM user_error_profile uep
                JOIN vocabulary v ON v.id=uep.vocabulary_id
                WHERE uep.user_id=? AND uep.vocabulary_id IS NOT NULL
                GROUP BY uep.vocabulary_id
                ORDER BY c DESC
                LIMIT 12
            """, (user_id,))
            weak_vocab = rows_to_dicts(cur.fetchall())
        except Exception:
            weak_vocab = []

        # Weak grammar
        weak_grammar: List[Dict[str, Any]] = []
        try:
            cur.execute("""
                SELECT uep.grammar_id AS grammar_point_id, COUNT(*) AS c,
                       gp.code, gp.name_vi, gp.pattern, gp.hsk_band
                FROM user_error_profile uep
                JOIN grammar_points gp ON gp.id=uep.grammar_id
                WHERE uep.user_id=? AND uep.grammar_id IS NOT NULL
                GROUP BY uep.grammar_id
                ORDER BY c DESC
                LIMIT 12
            """, (user_id,))
            weak_grammar = rows_to_dicts(cur.fetchall())
        except Exception:
            weak_grammar = []

        # Top domains by errors
        top_domains: List[Dict[str, Any]] = []
        try:
            cur.execute("""
                SELECT d.id, d.code, d.name_vi, COUNT(*) AS c
                FROM user_error_profile uep
                JOIN vocab_domains vd ON vd.vocabulary_id = uep.vocabulary_id
                JOIN domains d ON d.id = vd.domain_id
                WHERE uep.user_id=? AND uep.vocabulary_id IS NOT NULL
                GROUP BY d.id
                ORDER BY c DESC
                LIMIT 8
            """, (user_id,))
            top_domains = rows_to_dicts(cur.fetchall())
        except Exception:
            top_domains = []

        return {
            "user": user,
            "goal": goal,
            "schedule_today": schedule,
            "due_count": due_count,
            "due_items": due_items,
            "weak_vocab": weak_vocab,
            "weak_grammar": weak_grammar,
            "top_domains": top_domains,
            "generated_at": datetime.utcnow().isoformat(),
        }
