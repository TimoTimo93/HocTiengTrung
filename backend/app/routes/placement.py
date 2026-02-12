from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime
import json

from ..db import db_conn
from ..auth import get_current_user
from ..migrations import ensure_schema
from ..quiz_engine import generate_quiz

router = APIRouter(prefix="/placement", tags=["placement"])

class PlacementStart(BaseModel):
    question_count: int = 30

class PlacementSubmit(BaseModel):
    quiz_result_id: int

def _uid(authorization: Optional[str]) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1

def _ensure_template(conn, qcount: int) -> int:
    name = "Placement Test"
    cur = conn.cursor()
    cur.execute("SELECT id FROM quiz_templates WHERE name=? LIMIT 1", (name,))
    row = cur.fetchone()
    if row:
        return int(row["id"])

    # build stratified pool
    vocab_ids = []
    per_band = max(3, qcount // 6)
    for band in ["1","2","3","4","5","6"]:
        cur.execute("SELECT id FROM vocabulary WHERE hsk_level=? ORDER BY RANDOM() LIMIT ?", (band, per_band * 40))
        vocab_ids += [int(r["id"]) for r in cur.fetchall()]
    if not vocab_ids:
        cur.execute("SELECT id FROM vocabulary ORDER BY RANDOM() LIMIT 1200")
        vocab_ids = [int(r["id"]) for r in cur.fetchall()]

    # grammar pool
    grammar_ids = []
    for band in ["1","2","3","4","5","6"]:
        cur.execute("SELECT id FROM grammar_points WHERE hsk_band=? ORDER BY RANDOM() LIMIT 80", (band,))
        grammar_ids += [int(r["id"]) for r in cur.fetchall()]

    config = {
        "question_count": qcount,
        "source": {"type":"vocab_ids", "vocab_ids": vocab_ids, "grammar_ids": grammar_ids},
        "question_mix": [
            {"type":"meaning_choice","count": int(qcount*0.5)},
            {"type":"pinyin_input","count": int(qcount*0.2)},
            {"type":"grammar_choice","count": int(qcount*0.3)},
        ],
        "question_type_configs": {
            "grammar_choice": {"mode":"fill_blank", "option_pool":"connectors", "use_story_sentences": True},
        },
        "review_ratio": 0.0
    }

    cur.execute(
        """
        INSERT INTO quiz_templates (name, description, quiz_type, question_count, time_limit, hsk_level, category, is_active)
        VALUES (?, ?, 'placement', ?, NULL, NULL, 'placement', 1)
        """,
        (name, "Adaptive placement test", qcount),
    )
    tpl_id = int(cur.lastrowid)
    cur.execute(
        "INSERT INTO quiz_template_configs (quiz_template_id, lesson_id, unit_id, config_json) VALUES (?, NULL, NULL, ?)",
        (tpl_id, json.dumps(config, ensure_ascii=False)),
    )
    conn.commit()
    return tpl_id

def _recommend_band(score: int) -> int:
    # heuristic mapping for 0-100
    if score >= 90: return 6
    if score >= 80: return 5
    if score >= 70: return 4
    if score >= 60: return 3
    if score >= 45: return 2
    return 1

@router.post("/start")
def start(payload: PlacementStart, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        tpl_id = _ensure_template(conn, int(payload.question_count or 30))
        out = generate_quiz(conn, scope="lesson", lesson_id=None, unit_id=None, user_id=user_id, quiz_template_id=tpl_id, review_ratio=0.0)
        out["mode"] = "placement"
        return out

@router.post("/submit")
def submit(payload: PlacementSubmit, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT score, total_questions, correct_answers FROM quiz_results WHERE id=? AND user_id=? LIMIT 1",
                    (payload.quiz_result_id, user_id))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="quiz_result not found")

        score = int(row["score"] or 0)
        band = _recommend_band(score)
        cur.execute("UPDATE users SET current_level=?, last_active=? WHERE id=?",
                    (band, datetime.utcnow().isoformat(), user_id))

        cur.execute(
            "INSERT INTO placement_attempts (user_id, created_at, quiz_result_id, score, recommended_hsk_band, detail_json) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, datetime.utcnow().isoformat(), payload.quiz_result_id, score, f"HSK{band}", json.dumps({"total_questions": row["total_questions"], "correct_answers": row["correct_answers"]})),
        )
        conn.commit()

        return {"recommended_band": f"HSK{band}", "current_level": band, "score": score}
