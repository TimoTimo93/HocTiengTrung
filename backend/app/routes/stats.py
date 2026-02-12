from fastapi import APIRouter, Header
from typing import Optional
from ..db import db_conn
from ..auth import get_current_user

router = APIRouter(prefix="/stats", tags=["stats"])

@router.get("/me")
def my_stats(authorization: Optional[str] = Header(default=None)):
    u = get_current_user(authorization)
    user_id = int(u["id"]) if u else 1
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, username, full_name, total_xp, streak_days, current_level FROM users WHERE id=? LIMIT 1", (user_id,))
        row = cur.fetchone()
        user = dict(row) if row else None

        cur.execute("""
            SELECT COUNT(*) AS due
            FROM user_vocabulary_srs
            WHERE user_id=? AND (next_review_date IS NULL OR date(next_review_date) <= date('now'))
        """, (user_id,))
        due = int(cur.fetchone()["due"])

        cur.execute("SELECT COUNT(*) AS learned FROM user_vocabulary_srs WHERE user_id=? AND repetitions>0", (user_id,))
        learned = int(cur.fetchone()["learned"])

        return {"user_id": user_id, "user": user, "due_reviews": due, "words_learned": learned}
