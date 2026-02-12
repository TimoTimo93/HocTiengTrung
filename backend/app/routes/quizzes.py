from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional

from ..db import db_conn
from ..auth import get_current_user
from ..migrations import ensure_schema
from ..quiz_engine import generate_quiz, generate_srs_review_quiz, srs_update_vocab, error_profile_bump
from ..gamification import log_xp, bump_metrics, evaluate_achievements

router = APIRouter(prefix="/quizzes", tags=["quizzes"])

def _resolve_user_id(payload_user_id, authorization):
    if payload_user_id:
        return int(payload_user_id)
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1


def _ensure_user(conn, user_id: int) -> None:
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE id = ? LIMIT 1", (user_id,))
    if cur.fetchone():
        return
    # Create a demo user row so foreign-key inserts are safe (even if PRAGMA foreign_keys=ON in future)
    cur.execute("""
        INSERT INTO users (id, username, email, password_hash, full_name)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, f"demo{user_id}", f"demo{user_id}@example.com", "", f"Demo User {user_id}"))


class StartQuiz(BaseModel):
    scope: str = "lesson"   # lesson | unit_checkpoint | srs_review
    lesson_id: Optional[int] = None
    unit_id: Optional[int] = None
    quiz_template_id: Optional[int] = None
    user_id: Optional[int] = None
    question_count: Optional[int] = None  # optional override
    review_ratio: Optional[float] = None  # 0..1 (SRS mix %) for lesson/checkpoint


def _get_srs_mix(conn, user_id: int, quiz_template_id: int | None = None) -> float:
    """Return user's SRS mix ratio (default 0.2).

    The frontend can override per-session via payload.review_ratio.
    This helper reads the user_settings table, and can be extended later to per-template overrides.
    """
    try:
        cur = conn.cursor()
        cur.execute("SELECT srs_mix_ratio FROM user_settings WHERE user_id=? LIMIT 1", (user_id,))
        row = cur.fetchone()
        if not row:
            cur.execute("INSERT INTO user_settings (user_id) VALUES (?)", (user_id,))
            conn.commit()
            cur.execute("SELECT srs_mix_ratio FROM user_settings WHERE user_id=? LIMIT 1", (user_id,))
            row = cur.fetchone()
        val = row["srs_mix_ratio"] if row else None
        return float(val) if val is not None else 0.2
    except Exception:
        return 0.2
class AnswerItem(BaseModel):
    question_id: str
    question_type: str
    is_correct: bool
    user_answer: Optional[str] = None
    correct_answer: Optional[str] = None
    time_spent: Optional[int] = 0
    vocabulary_id: Optional[int] = None
    grammar_point_id: Optional[int] = None
    error_type: Optional[str] = "unknown"

class SubmitQuiz(BaseModel):
    user_id: int | None = None
    quiz_template_id: Optional[int] = None
    total_questions: int
    correct_answers: int
    score: int
    time_taken: int = 0
    answers: Optional[List[AnswerItem]] = None

@router.post("/start")
def start_quiz(payload: StartQuiz, authorization: str | None = Header(default=None)):
    # validate scope
    scope = payload.scope or "lesson"
    if scope not in ("lesson", "unit_checkpoint", "srs_review"):
        raise HTTPException(status_code=400, detail="scope must be 'lesson' or 'unit_checkpoint' or 'srs_review'")

    if not payload.quiz_template_id:
        if scope == "lesson" and not payload.lesson_id:
            raise HTTPException(status_code=400, detail="lesson_id is required for scope=lesson (unless quiz_template_id provided).")
        if scope == "unit_checkpoint" and not payload.unit_id:
            raise HTTPException(status_code=400, detail="unit_id is required for scope=unit_checkpoint (unless quiz_template_id provided).")

    with db_conn() as conn:
        ensure_schema(conn)
        uid = _resolve_user_id(payload.user_id, authorization)

        # Special: standalone SRS review quiz
        if scope == "srs_review":
            _ensure_user(conn, uid)
            out = generate_srs_review_quiz(conn, user_id=uid, question_count=payload.question_count or 12)
            return {
                "scope": scope,
                "lesson_id": None,
                "unit_id": None,
                "quiz_template": out["quiz_template"],
                "config": out["config"],
                "question_count": len(out["questions"]),
                "questions": out["questions"],
            }
        try:
            out = generate_quiz(
                conn,
                scope=scope,
                lesson_id=payload.lesson_id,
                unit_id=payload.unit_id,
                user_id=uid,
                quiz_template_id=payload.quiz_template_id,
                override_question_count=payload.question_count,
                review_ratio=payload.review_ratio if payload.review_ratio is not None else _get_srs_mix(conn, uid, payload.quiz_template_id),
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        return {
            "scope": scope,
            "lesson_id": payload.lesson_id,
            "unit_id": payload.unit_id,
            "quiz_template": out["quiz_template"],
            "config": out["config"],
            "question_count": len(out["questions"]),
            "questions": out["questions"],
        }

@router.post("/submit")
def submit_quiz(payload: SubmitQuiz, authorization: str | None = Header(default=None)):
    """
    Submit quiz results and update:
      - quiz_results
      - quiz_questions (optional per-question)
      - user_vocabulary_srs (for vocab questions)
      - user_error_profile (for wrong answers)
    """
    with db_conn() as conn:
        ensure_schema(conn)
        uid = _resolve_user_id(payload.user_id, authorization)

        cur = conn.cursor()
        _ensure_user(conn, uid)

        # Save summary result
        cur.execute("""
            INSERT INTO quiz_results (user_id, quiz_template_id, score, total_questions, correct_answers, time_taken)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (uid, payload.quiz_template_id, payload.score, payload.total_questions, payload.correct_answers, payload.time_taken))
        quiz_result_id = cur.lastrowid

        # Save per-question and update SRS/profile
        if payload.answers:
            for a in payload.answers:
                cur.execute("""
                    INSERT INTO quiz_questions (quiz_result_id, vocabulary_id, question_type, user_answer, correct_answer, is_correct, time_spent, question_id, grammar_point_id, error_type, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    quiz_result_id,
                    a.vocabulary_id,
                    a.question_type,
                    a.user_answer,
                    a.correct_answer,
                    1 if a.is_correct else 0,
                    a.time_spent or 0,
                    a.question_id,
                    a.grammar_point_id,
                    a.error_type,
                    None
                ))

                # SRS update for vocab items
                if a.vocabulary_id is not None:
                    try:
                        srs_update_vocab(conn, uid, int(a.vocabulary_id), bool(a.is_correct))
                    except Exception:
                        # keep quiz submit robust even if srs fails on one item
                        pass
                    if not a.is_correct:
                        error_profile_bump(conn, uid, vocabulary_id=int(a.vocabulary_id), error_type=a.error_type or "vocab")

                # Error profile for grammar
                if a.grammar_point_id is not None and not a.is_correct:
                    error_profile_bump(conn, uid, grammar_id=int(a.grammar_point_id), error_type=a.error_type or "grammar")
        # Award base XP
        try:
            base_xp = int(max(0, int(payload.correct_answers or 0)) * 10)
        except Exception:
            base_xp = 0
        try:
            cur.execute("UPDATE users SET total_xp = COALESCE(total_xp,0) + ?, last_active=? WHERE id=?", (base_xp, __import__('datetime').datetime.utcnow().isoformat(), uid))
            log_xp(conn, uid, base_xp, source="quiz", meta={"quiz_type": quiz_type, "category": category, "quiz_template_id": payload.quiz_template_id})
        except Exception:
            pass

        # Metrics & achievements (lazy-eval)
        try:
            bump_metrics(conn, uid, quiz_type, category, int(payload.total_questions or 0), int(payload.correct_answers or 0))
        except Exception:
            pass
        newly_earned = []
        try:
            newly_earned = evaluate_achievements(conn, uid)
        except Exception:
            newly_earned = []

        conn.commit()

    return {"quiz_result_id": quiz_result_id, "saved": True, "base_xp": base_xp, "new_achievements": newly_earned}
