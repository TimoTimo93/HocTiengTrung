from fastapi import APIRouter, Header
from typing import Optional, Dict, Any, List
from datetime import datetime

from ..db import db_conn
from ..auth import get_current_user
from ..migrations import ensure_schema

router = APIRouter(prefix="/recommendations", tags=["recommendations"])

def _uid(authorization: Optional[str]) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1

@router.get("/me")
def get_recommendations(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()

        # Due SRS count
        due_count = 0
        try:
            cur.execute("""
                SELECT COUNT(*) AS c
                FROM user_vocabulary_srs
                WHERE user_id=? AND next_review_date IS NOT NULL AND date(next_review_date) <= date('now')
            """, (user_id,))
            due_count = int((cur.fetchone() or {"c": 0})["c"])
        except Exception:
            due_count = 0

        # Top domain errors (last 30d) via user_error_profile + vocab_domains
        top_domain = None
        try:
            cur.execute("""
                SELECT d.id, d.code, d.name_vi, COUNT(*) AS c
                FROM user_error_profile uep
                JOIN vocab_domains vd ON vd.vocabulary_id = uep.vocabulary_id
                JOIN domains d ON d.id = vd.domain_id
                WHERE uep.user_id=? AND uep.vocabulary_id IS NOT NULL
                GROUP BY d.id
                ORDER BY c DESC
                LIMIT 1
            """, (user_id,))
            row = cur.fetchone()
            if row:
                top_domain = {"id": int(row["id"]), "code": row["code"], "name_vi": row["name_vi"], "count": int(row["c"])}
        except Exception:
            top_domain = None

        # Top grammar band errors
        top_band = None
        try:
            cur.execute("""
                SELECT gp.hsk_band AS band, COUNT(*) AS c
                FROM user_error_profile uep
                JOIN grammar_points gp ON gp.id = uep.grammar_id
                WHERE uep.user_id=? AND uep.grammar_id IS NOT NULL
                GROUP BY gp.hsk_band
                ORDER BY c DESC
                LIMIT 1
            """, (user_id,))
            row = cur.fetchone()
            if row:
                top_band = {"band": row["band"], "count": int(row["c"])}
        except Exception:
            top_band = None

        # Weakness score
        weakness = 0
        try:
            cur.execute("""
                SELECT COUNT(*) AS c
                FROM user_error_profile
                WHERE user_id=? AND (vocabulary_id IS NOT NULL OR grammar_id IS NOT NULL)
            """, (user_id,))
            weakness = int((cur.fetchone() or {"c": 0})["c"])
        except Exception:
            weakness = 0

        actions: List[Dict[str, Any]] = []
        if due_count >= 10:
            actions.append({
                "type":"srs_review",
                "title":"Ôn SRS (100%)",
                "subtitle": f"Bạn đang có {due_count} mục đến hạn.",
                "endpoint": "/srs/due/me"
            })
        if weakness >= 10:
            actions.append({
                "type":"weakness",
                "title":"Weakness Trainer",
                "subtitle":"Tập trung vào điểm bạn hay sai nhất để tiến nhanh hơn.",
                "endpoint": "/practice/weakness/start"
            })
        if top_domain:
            actions.append({
                "type":"domain",
                "title": f"Luyện chuyên ngành: {top_domain['name_vi']}",
                "subtitle": f"Từ chuyên ngành này bạn sai nhiều ({top_domain['count']} lần).",
                "endpoint": "/practice/domain/start",
                "params": {"domain_id": top_domain["id"]}
            })
        if top_band:
            actions.append({
                "type":"grammar_focus",
                "title": f"Luyện ngữ pháp HSK {top_band['band']}",
                "subtitle": f"Bạn hay sai ngữ pháp band này ({top_band['count']} lần).",
                "endpoint": "/practice/grammar/start",
                "params": {"hsk_band": str(top_band["band"])}
            })

        # Basic profile
        cur.execute("SELECT id, username, total_xp, streak_days, current_level FROM users WHERE id=? LIMIT 1", (user_id,))
        u = cur.fetchone()
        user = dict(u) if u else {"id": user_id, "total_xp": 0, "streak_days": 0, "current_level": 1}

        return {"user": user, "due_count": due_count, "actions": actions, "generated_at": datetime.utcnow().isoformat()}
