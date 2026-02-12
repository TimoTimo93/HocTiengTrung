from fastapi import APIRouter, Query, Header
from ..db import db_conn
from ..utils import rows_to_dicts
from ..auth import get_current_user

router = APIRouter(prefix="/community", tags=["community"])

@router.get("/leaderboard")
def leaderboard(period: str = Query("weekly", pattern="^(weekly|monthly|yearly|total)$"), limit: int = 50):
    """Leaderboard động dựa trên xp_events (fallback: bảng leaderboard nếu hệ thống cũ còn dùng)."""
    days = {"weekly": 7, "monthly": 30, "yearly": 365}.get(period)
    with db_conn() as conn:
        cur = conn.cursor()

        # Prefer xp_events (new)
        try:
            if period == "total":
                cur.execute("""
                    SELECT u.id AS user_id, u.username, u.full_name, COALESCE(u.total_xp,0) AS xp,
                           0 AS total_words, COALESCE(u.streak_days,0) AS longest_streak
                    FROM users u
                    ORDER BY xp DESC
                    LIMIT ?
                """, (limit,))
                rows = cur.fetchall()
                return rows_to_dicts(rows)

            cur.execute("""
                SELECT xe.user_id, u.username, u.full_name, SUM(xe.xp) AS xp,
                       0 AS total_words, COALESCE(u.streak_days,0) AS longest_streak
                FROM xp_events xe
                LEFT JOIN users u ON u.id = xe.user_id
                WHERE datetime(xe.created_at) >= datetime('now', ?)
                GROUP BY xe.user_id
                ORDER BY xp DESC
                LIMIT ?
            """, (f'-{int(days)} day', limit))
            rows = cur.fetchall()
            if rows:
                return rows_to_dicts(rows)
        except Exception:
            pass

        # Fallback: legacy leaderboard table
        col = {"weekly":"weekly_xp","monthly":"monthly_xp","total":"total_xp"}.get(period, "weekly_xp")
        cur.execute(f"""
            SELECT lb.user_id, u.username, u.full_name, lb.{col} as xp, lb.total_words, lb.longest_streak
            FROM leaderboard lb
            LEFT JOIN users u ON u.id = lb.user_id
            ORDER BY lb.{col} DESC
            LIMIT ?
        """, (limit,))
        return rows_to_dicts(cur.fetchall())

@router.get("/comments/recent")@router.get("/comments/recent")
def recent_comments(limit: int = 50):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT c.id, c.user_id, u.username, c.lesson_id, c.vocabulary_id, c.content, c.likes, c.created_at
            FROM comments c
            LEFT JOIN users u ON u.id = c.user_id
            ORDER BY c.created_at DESC
            LIMIT ?
        """, (limit,))
        return rows_to_dicts(cur.fetchall())

from pydantic import BaseModel
from fastapi import HTTPException

class CommentCreate(BaseModel):
    user_id: int | None = None
    content: str
    lesson_id: int | None = None
    vocabulary_id: int | None = None

@router.post("/comments")
def post_comment(payload: CommentCreate, authorization: str | None = Header(default=None)):
    content = (payload.content or "").strip()
    u = get_current_user(authorization)
    user_id = int(payload.user_id) if payload.user_id else (int(u["id"]) if u else 1)

    if not content:
        raise HTTPException(status_code=400, detail="content is required")
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO comments (user_id, lesson_id, vocabulary_id, content, likes)
            VALUES (?, ?, ?, ?, 0)
        """, (user_id, payload.lesson_id, payload.vocabulary_id, content))
        conn.commit()
        return {"id": cur.lastrowid, "saved": True}

@router.post("/comments/{comment_id}/like")
def like_comment(comment_id: int):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE comments SET likes = COALESCE(likes,0) + 1 WHERE id=?", (comment_id,))
        conn.commit()
        return {"saved": True}
