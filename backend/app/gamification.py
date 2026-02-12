from __future__ import annotations
from typing import Any, Dict, List, Optional
from datetime import datetime
import json

def _utc_now() -> str:
    return datetime.utcnow().isoformat()

def log_xp(conn, user_id: int, xp: int, source: str, meta: Optional[Dict[str, Any]] = None) -> None:
    xp = int(xp or 0)
    if xp == 0:
        return
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO xp_events (user_id, created_at, xp, source, meta_json) VALUES (?, ?, ?, ?, ?)",
        (user_id, _utc_now(), xp, source, json.dumps(meta or {}, ensure_ascii=False)),
    )

def _ensure_user_metrics(conn, user_id: int) -> None:
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO user_metrics (user_id) VALUES (?)", (user_id,))

def bump_metrics(conn, user_id: int, quiz_type: str, category: str, total_answers: int, correct_answers: int) -> None:
    _ensure_user_metrics(conn, user_id)
    cur = conn.cursor()
    cur.execute(
        "UPDATE user_metrics SET total_quizzes = COALESCE(total_quizzes,0) + 1, "
        "total_answers = COALESCE(total_answers,0) + ?, "
        "srs_answers = COALESCE(srs_answers,0) + ?, "
        "domain_correct = COALESCE(domain_correct,0) + ?, "
        "last_updated = ? "
        "WHERE user_id = ?",
        (
            int(total_answers or 0),
            int(total_answers or 0) if quiz_type == "srs_review" else 0,
            int(correct_answers or 0) if category == "domain" else 0,
            _utc_now(),
            user_id,
        ),
    )

def _get_achievement_by_code(conn, code: str) -> Optional[Dict[str, Any]]:
    cur = conn.cursor()
    cur.execute("SELECT * FROM achievements WHERE code=? LIMIT 1", (code,))
    row = cur.fetchone()
    return dict(row) if row else None

def _has_user_achievement(conn, user_id: int, achievement_id: int) -> bool:
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM user_achievements WHERE user_id=? AND achievement_id=? LIMIT 1", (user_id, achievement_id))
    return cur.fetchone() is not None

def award_achievement(conn, user_id: int, code: str) -> Optional[Dict[str, Any]]:
    ach = _get_achievement_by_code(conn, code)
    if not ach:
        return None
    ach_id = int(ach["id"])
    if _has_user_achievement(conn, user_id, ach_id):
        return None
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO user_achievements (user_id, achievement_id, earned_at, claimed) VALUES (?, ?, ?, 0)",
        (user_id, ach_id, _utc_now()),
    )
    return ach

def evaluate_achievements(conn, user_id: int) -> List[Dict[str, Any]]:
    earned: List[Dict[str, Any]] = []
    cur = conn.cursor()

    # FIRST_QUIZ
    try:
        cur.execute("SELECT COUNT(*) AS c FROM quiz_results WHERE user_id=?", (user_id,))
        if int(cur.fetchone()["c"]) >= 1:
            a = award_achievement(conn, user_id, "FIRST_QUIZ")
            if a: earned.append(a)
    except Exception:
        pass

    # STREAK_3 / STREAK_7
    try:
        cur.execute("SELECT streak_days FROM users WHERE id=? LIMIT 1", (user_id,))
        row = cur.fetchone()
        s = int(row["streak_days"] or 0) if row else 0
        if s >= 3:
            a = award_achievement(conn, user_id, "STREAK_3")
            if a: earned.append(a)
        if s >= 7:
            a = award_achievement(conn, user_id, "STREAK_7")
            if a: earned.append(a)
    except Exception:
        pass

    # SRS_50
    try:
        _ensure_user_metrics(conn, user_id)
        cur.execute("SELECT srs_answers FROM user_metrics WHERE user_id=? LIMIT 1", (user_id,))
        row = cur.fetchone()
        srs = int(row["srs_answers"] or 0) if row else 0
        if srs >= 50:
            a = award_achievement(conn, user_id, "SRS_50")
            if a: earned.append(a)
    except Exception:
        pass

    # DOMAIN_100
    try:
        _ensure_user_metrics(conn, user_id)
        cur.execute("SELECT domain_correct FROM user_metrics WHERE user_id=? LIMIT 1", (user_id,))
        row = cur.fetchone()
        dc = int(row["domain_correct"] or 0) if row else 0
        if dc >= 100:
            a = award_achievement(conn, user_id, "DOMAIN_100")
            if a: earned.append(a)
    except Exception:
        pass

    return earned
