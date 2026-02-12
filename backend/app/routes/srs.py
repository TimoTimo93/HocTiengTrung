from fastapi import APIRouter, Query, HTTPException, Header
from pydantic import BaseModel
from datetime import date, timedelta
from typing import List, Optional, Dict, Any

from ..db import db_conn
from ..utils import rows_to_dicts
from ..quiz_engine import srs_update_vocab
from ..auth import get_current_user

router = APIRouter(prefix="/srs", tags=["srs"])

class GradePayload(BaseModel):
    user_id: int | None = None
    vocabulary_id: int
    grade: str = "good"  # again | good | easy

@router.get("/due")
def due(user_id: int = 1, limit: int = Query(50, ge=1, le=500)):
    """Return due SRS vocab items (joined with vocabulary table)."""
    today = date.today().isoformat()
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT s.vocabulary_id, s.next_review_date, s.stage, s.total_reviews, s.correct_reviews,
                   v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.word_type,
                   v.image_url, v.audio_url, v.hsk_level, v.hsk_band, v.category
            FROM user_vocabulary_srs s
            JOIN vocabulary v ON v.id = s.vocabulary_id
            WHERE s.user_id = ?
              AND (s.next_review_date IS NULL OR s.next_review_date <= ?)
            ORDER BY
              CASE WHEN s.next_review_date IS NULL THEN 0 ELSE 1 END,
              s.next_review_date ASC,
              s.total_reviews ASC
            LIMIT ?
        """, (user_id, today, limit))
        rows = rows_to_dicts(cur.fetchall())

        # If user has no due items, provide a gentle starter batch (top frequency HSK1/2)
        if not rows:
            cur.execute("""
                SELECT id as vocabulary_id, simplified, traditional, pinyin, vietnamese_meaning, word_type,
                       image_url, audio_url, hsk_level, hsk_band, category
                FROM vocabulary
                WHERE hsk_level IN (1,2)
                ORDER BY frequency_rank ASC, id ASC
                LIMIT ?
            """, (min(limit, 30),))
            rows = rows_to_dicts(cur.fetchall())
            # Mark as "new"
            for r in rows:
                r["stage"] = "new"
                r["next_review_date"] = None
                r["total_reviews"] = 0
                r["correct_reviews"] = 0

        return rows

@router.post("/grade")
def grade(payload: GradePayload):
    grade = (payload.grade or "good").lower().strip()
    if grade not in ("again", "good", "easy"):
        raise HTTPException(status_code=400, detail="grade must be again|good|easy")

    correct = grade in ("good", "easy")

    with db_conn() as conn:
        # ensure row exists and update base
        srs_update_vocab(conn, payload.user_id, payload.vocabulary_id, correct)

        # small bonus for EASY
        if grade == "easy":
            cur = conn.cursor()
            cur.execute("""
                SELECT id, ease_factor, interval_days
                FROM user_vocabulary_srs
                WHERE user_id=? AND vocabulary_id=?
                LIMIT 1
            """, (payload.user_id, payload.vocabulary_id))
            row = cur.fetchone()
            if row:
                ef = float(row["ease_factor"] or 2.5) + 0.10
                interval = int(row["interval_days"] or 1) + 1
                next_date = (date.today() + timedelta(days=interval)).isoformat()
                cur.execute("""
                    UPDATE user_vocabulary_srs
                    SET ease_factor=?, interval_days=?, next_review_date=?, stage='review'
                    WHERE id=?
                """, (ef, interval, next_date, row["id"]))

        conn.commit()

        return {"saved": True, "grade": grade, "correct": correct}


@router.get("/due/me")
def due_me(authorization: str | None = Header(default=None), limit: int = Query(50, ge=1, le=500)):
    u = get_current_user(authorization)
    user_id = int(u["id"]) if u else 1
    return due(user_id=user_id, limit=limit)

@router.post("/grade/me")
def grade_me(payload: GradePayload, authorization: str | None = Header(default=None)):
    u = get_current_user(authorization)
    user_id = int(payload.user_id) if payload.user_id else (int(u["id"]) if u else 1)
    payload.user_id = user_id
    return grade(payload)
