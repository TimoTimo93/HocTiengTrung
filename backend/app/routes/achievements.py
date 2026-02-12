from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime

from ..db import db_conn
from ..auth import get_current_user
from ..migrations import ensure_schema
from ..gamification import log_xp

router = APIRouter(prefix="/achievements", tags=["achievements"])

def _uid(authorization: Optional[str]) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1

@router.get("/me")
def my_achievements(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("""
            SELECT a.id, a.code, a.name_vi, a.description_vi, a.xp_reward,
                   ua.earned_at, ua.claimed, ua.claimed_at
            FROM achievements a
            LEFT JOIN user_achievements ua
              ON ua.achievement_id = a.id AND ua.user_id = ?
            ORDER BY a.id ASC
        """, (user_id,))
        items = [dict(r) for r in cur.fetchall()]
        earned = [x for x in items if x.get("earned_at")]
        unclaimed = [x for x in earned if not x.get("claimed")]
        return {"user_id": user_id, "items": items, "earned_count": len(earned), "unclaimed_count": len(unclaimed)}

class ClaimPayload(BaseModel):
    code: str

@router.post("/claim")
def claim(payload: ClaimPayload, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    code = (payload.code or "").strip()
    if not code:
        raise HTTPException(status_code=400, detail="code is required")

    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT id, xp_reward FROM achievements WHERE code=? LIMIT 1", (code,))
        a = cur.fetchone()
        if not a:
            raise HTTPException(status_code=404, detail="achievement not found")

        ach_id = int(a["id"])
        xp = int(a["xp_reward"] or 0)

        cur.execute("SELECT id, claimed FROM user_achievements WHERE user_id=? AND achievement_id=? LIMIT 1",
                    (user_id, ach_id))
        ua = cur.fetchone()
        if not ua:
            raise HTTPException(status_code=400, detail="achievement not earned yet")
        if int(ua["claimed"] or 0) == 1:
            return {"claimed": False, "already": True}

        cur.execute("UPDATE user_achievements SET claimed=1, claimed_at=? WHERE id=?",
                    (datetime.utcnow().isoformat(), int(ua["id"])))
        if xp:
            cur.execute("UPDATE users SET total_xp = COALESCE(total_xp,0) + ? WHERE id=?", (xp, user_id))
            try:
                log_xp(conn, user_id, xp, source="achievement", meta={"code": code})
            except Exception:
                pass

        conn.commit()
        return {"claimed": True, "xp_reward": xp, "code": code}
