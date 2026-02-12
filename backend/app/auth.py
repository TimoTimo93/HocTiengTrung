import secrets
from datetime import datetime
from typing import Optional, Dict, Any

from fastapi import Header, HTTPException

from .db import db_conn
from .migrations import ensure_schema

TOKEN_PREFIX = "hsk_"

def _utc_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"

def _ensure(conn):
    ensure_schema(conn)

def create_token(conn, user_id: int) -> str:
    _ensure(conn)
    token = TOKEN_PREFIX + secrets.token_urlsafe(24)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO auth_tokens (token, user_id, created_at, last_used_at) VALUES (?, ?, ?, ?)",
        (token, user_id, _utc_iso(), _utc_iso()),
    )
    conn.commit()
    return token

def get_user_by_token(conn, token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    _ensure(conn)
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM auth_tokens WHERE token=? LIMIT 1", (token,))
    row = cur.fetchone()
    if not row:
        return None
    user_id = int(row["user_id"])
    cur.execute("UPDATE auth_tokens SET last_used_at=? WHERE token=?", (_utc_iso(), token))
    conn.commit()
    cur.execute("SELECT * FROM users WHERE id=? LIMIT 1", (user_id,))
    u = cur.fetchone()
    return dict(u) if u else None

def get_current_user(authorization: Optional[str]) -> Optional[Dict[str, Any]]:
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1].strip()
    with db_conn() as conn:
        return get_user_by_token(conn, token)

def require_user(authorization: Optional[str]) -> Dict[str, Any]:
    u = get_current_user(authorization)
    if not u:
        raise HTTPException(status_code=401, detail="Missing or invalid token. Call POST /auth/guest first.")
    return u
