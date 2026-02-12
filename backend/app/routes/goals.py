from fastapi import APIRouter, Header
from pydantic import BaseModel
from typing import Optional
import json
from datetime import datetime, date

from ..db import db_conn
from ..auth import get_current_user

router = APIRouter(prefix="/goals", tags=["goals"])

class GoalUpsert(BaseModel):
    target_hsk_band: Optional[str] = None
    target_date: Optional[str] = None  # YYYY-MM-DD
    pace_words_per_day: Optional[int] = None
    pace_lessons_per_week: Optional[int] = None
    focus_domains: Optional[list[str]] = None
    active: Optional[bool] = True

@router.get("/me")
def get_goal(authorization: Optional[str] = Header(default=None)):
    u = get_current_user(authorization)
    user_id = int(u["id"]) if u else 1
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM user_goals WHERE user_id=? AND active=1 ORDER BY id DESC LIMIT 1", (user_id,))
        row = cur.fetchone()
        if not row:
            return {"user_id": user_id, "goal": None}
        d = dict(row)
        try:
            d["focus_domains"] = json.loads(d.get("focus_domains") or "[]")
        except Exception:
            pass
        return {"user_id": user_id, "goal": d}

@router.put("/me")
def upsert_goal(payload: GoalUpsert, authorization: Optional[str] = Header(default=None)):
    u = get_current_user(authorization)
    user_id = int(u["id"]) if u else 1
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE user_goals SET active=0 WHERE user_id=?", (user_id,))
        cur.execute("""
            INSERT INTO user_goals (user_id, target_hsk_band, target_date, pace_words_per_day, pace_lessons_per_week, focus_domains, active)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            payload.target_hsk_band or "HSK6",
            payload.target_date,
            payload.pace_words_per_day or 30,
            payload.pace_lessons_per_week or 5,
            json.dumps(payload.focus_domains or [], ensure_ascii=False),
            1 if (payload.active is None or payload.active) else 0,
        ))
        conn.commit()
        return get_goal(authorization)

@router.get("/me/plan")
def goal_plan(authorization: Optional[str] = Header(default=None)):
    # lightweight dynamic roadmap: compute daily quotas
    u = get_current_user(authorization)
    user_id = int(u["id"]) if u else 1
    g = get_goal(authorization)["goal"]
    if not g:
        return {"user_id": user_id, "plan": None}

    target_date = g.get("target_date")
    try:
        td = datetime.strptime(target_date, "%Y-%m-%d").date() if target_date else None
    except Exception:
        td = None
    today = date.today()
    days_left = max(1, (td - today).days) if td else 180

    pace_words = int(g.get("pace_words_per_day") or 30)
    pace_lessons_week = int(g.get("pace_lessons_per_week") or 5)

    return {
        "user_id": user_id,
        "plan": {
            "target_hsk_band": g.get("target_hsk_band"),
            "target_date": target_date,
            "days_left": days_left,
            "suggested_words_per_day": pace_words,
            "suggested_lessons_per_week": pace_lessons_week,
        }
    }
