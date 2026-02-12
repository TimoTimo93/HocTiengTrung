from fastapi import APIRouter, Header
from pydantic import BaseModel
from typing import Optional

from ..db import db_conn
from ..migrations import ensure_schema
from ..auth import create_token, get_user_by_token

router = APIRouter(prefix="/auth", tags=["auth"])

class GuestCreate(BaseModel):
    username: Optional[str] = None

@router.post("/guest")
def create_guest(payload: GuestCreate | None = None):
    payload = payload or GuestCreate()
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()

        # allocate id
        cur.execute("SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM users")
        next_id = int(cur.fetchone()["next_id"])
        uname = (payload.username or f"guest{next_id}").strip()[:32]

        cur.execute("""
            INSERT INTO users (id, username, email, password_hash, full_name, total_xp, streak_days, created_at, last_active)
            VALUES (?, ?, ?, '', ?, 0, 0, datetime('now'), datetime('now'))
        """, (next_id, uname, f"{uname}@example.com", uname))
        conn.commit()

        token = create_token(conn, next_id)
        cur.execute("SELECT * FROM users WHERE id=? LIMIT 1", (next_id,))
        user = dict(cur.fetchone())
        return {"token": token, "user": user}

@router.get("/me")
def me(authorization: Optional[str] = Header(default=None)):
    if not authorization:
        return {"user": None}
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return {"user": None}
    token = parts[1].strip()
    with db_conn() as conn:
        u = get_user_by_token(conn, token)
        return {"user": u}
