from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional
import json

from ..db import db_conn
from ..auth import get_current_user
from ..quiz_engine import generate_quiz

router = APIRouter(prefix="/practice", tags=["practice"])

class WeaknessStart(BaseModel):
    question_count: Optional[int] = 20
    max_vocab: Optional[int] = 40
    max_grammar: Optional[int] = 20
    review_ratio: Optional[float] = 0.0

class DomainStart(BaseModel):
    domain_id: int
    question_count: Optional[int] = 20
    review_ratio: Optional[float] = 0.15

class GrammarFocusStart(BaseModel):
    hsk_band: Optional[str] = None  # "1".."6" or "7-9"
    question_count: Optional[int] = 20
    review_ratio: Optional[float] = 0.0

def _ensure_template(conn, name: str, config: dict) -> int:
    cur = conn.cursor()
    cur.execute("SELECT id FROM quiz_templates WHERE name=? LIMIT 1", (name,))
    row = cur.fetchone()
    if row:
        tpl_id = int(row["id"])
        # ensure config row exists
        cur.execute("SELECT 1 FROM quiz_template_configs WHERE quiz_template_id=? LIMIT 1", (tpl_id,))
        if not cur.fetchone():
            cur.execute(
                "INSERT INTO quiz_template_configs (quiz_template_id, lesson_id, unit_id, config_json) VALUES (?, NULL, NULL, ?)",
                (tpl_id, json.dumps(config, ensure_ascii=False)),
            )
        return tpl_id

    cur.execute(
        """
        INSERT INTO quiz_templates (name, description, quiz_type, question_count, time_limit, hsk_level, category, is_active)
        VALUES (?, ?, ?, ?, NULL, NULL, ?, 1)
        """,
        (name, f"Auto-generated practice template: {name}", "practice", int(config.get("question_count", 20)), "practice"),
    )
    tpl_id = int(cur.lastrowid)
    cur.execute(
        "INSERT INTO quiz_template_configs (quiz_template_id, lesson_id, unit_id, config_json) VALUES (?, NULL, NULL, ?)",
        (tpl_id, json.dumps(config, ensure_ascii=False)),
    )
    conn.commit()
    return tpl_id

@router.post("/weakness/start")
def start_weakness(payload: WeaknessStart, authorization: Optional[str] = Header(default=None)):
    user = get_current_user(authorization)
    user_id = int(user["id"]) if user else 1
    with db_conn() as conn:
        cur = conn.cursor()
        # weakest vocab + grammar
        cur.execute("""
            SELECT vocabulary_id, SUM(error_count) AS c
            FROM user_error_profile
            WHERE user_id=? AND vocabulary_id IS NOT NULL
            GROUP BY vocabulary_id
            ORDER BY c DESC, MAX(last_error_at) DESC
            LIMIT ?
        """, (user_id, int(payload.max_vocab or 40)))
        vocab_ids = [int(r["vocabulary_id"]) for r in cur.fetchall() if r["vocabulary_id"] is not None]

        cur.execute("""
            SELECT grammar_id, SUM(error_count) AS c
            FROM user_error_profile
            WHERE user_id=? AND grammar_id IS NOT NULL
            GROUP BY grammar_id
            ORDER BY c DESC, MAX(last_error_at) DESC
            LIMIT ?
        """, (user_id, int(payload.max_grammar or 20)))
        grammar_ids = [int(r["grammar_id"]) for r in cur.fetchall() if r["grammar_id"] is not None]

        if not vocab_ids:
            cur.execute("SELECT id FROM vocabulary ORDER BY RANDOM() LIMIT 30")
            vocab_ids = [int(r["id"]) for r in cur.fetchall()]

        config = {
            "question_count": int(payload.question_count or 20),
            "source": {"type": "vocab_ids", "vocab_ids": vocab_ids, "grammar_ids": grammar_ids},
            "question_mix": [
                {"type":"meaning_choice","count":8},
                {"type":"pinyin_input","count":4},
                {"type":"listening_choice","count":4},
                {"type":"grammar_choice","count":2},
                {"type":"sentence_order","count":2}
            ],
            "question_type_configs": {
                "grammar_choice": {"mode":"fill_blank", "option_pool":"connectors", "use_story_sentences": True},
                "sentence_order": {"prefer_story_sentences": True}
            },
            "review_ratio": float(payload.review_ratio or 0.0),
        }
        tpl_id = _ensure_template(conn, "Weakness Trainer", config)
        # always update config_json each run to inject current ids
        cur.execute("UPDATE quiz_template_configs SET config_json=? WHERE quiz_template_id=?",
                    (json.dumps(config, ensure_ascii=False), tpl_id))
        cur.execute("UPDATE quiz_templates SET question_count=? WHERE id=?", (int(payload.question_count or 20), tpl_id))
        conn.commit()

        out = generate_quiz(
            conn,
            scope="lesson",
            lesson_id=None,
            unit_id=None,
            user_id=user_id,
            quiz_template_id=tpl_id,
            override_question_count=int(payload.question_count or 20),
            review_ratio=float(payload.review_ratio or 0.0),
        )
        return {"mode":"weakness", "user_id":user_id, **out}

@router.post("/domain/start")
def start_domain(payload: DomainStart, authorization: Optional[str] = Header(default=None)):
    user = get_current_user(authorization)
    user_id = int(user["id"]) if user else 1
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT code, name_vi FROM domains WHERE id=? LIMIT 1", (payload.domain_id,))
        d = cur.fetchone()
        if not d:
            raise HTTPException(status_code=404, detail="domain not found")

        cur.execute("""
            SELECT vd.vocabulary_id
            FROM vocab_domains vd
            JOIN vocabulary v ON v.id = vd.vocabulary_id
            WHERE vd.domain_id=?
            ORDER BY RANDOM()
            LIMIT 400
        """, (payload.domain_id,))
        vocab_ids = [int(r["vocabulary_id"]) for r in cur.fetchall()]
        if not vocab_ids:
            raise HTTPException(status_code=400, detail="domain has no mapped vocab")

        # pick grammar points from HSK band 1-6 mostly
        cur.execute("SELECT id FROM grammar_points WHERE hsk_band IN ('2','3','4','5','6') ORDER BY RANDOM() LIMIT 30")
        grammar_ids = [int(r["id"]) for r in cur.fetchall()]

        config = {
            "question_count": int(payload.question_count or 20),
            "source": {"type":"vocab_ids", "vocab_ids": vocab_ids, "grammar_ids": grammar_ids},
            "question_mix": [
                {"type":"meaning_choice","count":8},
                {"type":"listening_choice","count":4},
                {"type":"pinyin_input","count":3},
                {"type":"grammar_choice","count":3},
                {"type":"sentence_order","count":2}
            ],
            "question_type_configs": {
                "grammar_choice": {"mode":"fill_blank", "option_pool":"connectors", "use_story_sentences": True},
                "sentence_order": {"prefer_story_sentences": True}
            },
            "review_ratio": float(payload.review_ratio or 0.15)
        }
        tpl_id = _ensure_template(conn, f"Domain Practice: {d['code']}", config)
        cur.execute("UPDATE quiz_template_configs SET config_json=? WHERE quiz_template_id=?",
                    (json.dumps(config, ensure_ascii=False), tpl_id))
        cur.execute("UPDATE quiz_templates SET question_count=? WHERE id=?", (int(payload.question_count or 20), tpl_id))
        conn.commit()

        out = generate_quiz(conn, scope="lesson", lesson_id=None, unit_id=None, user_id=user_id, quiz_template_id=tpl_id,
                           override_question_count=int(payload.question_count or 20),
                           review_ratio=float(payload.review_ratio or 0.15))
        return {"mode":"domain", "domain": {"id": payload.domain_id, "code": d["code"], "name_vi": d["name_vi"]}, **out}

@router.post("/grammar/start")
def start_grammar(payload: GrammarFocusStart, authorization: Optional[str] = Header(default=None)):
    user = get_current_user(authorization)
    user_id = int(user["id"]) if user else 1
    band = payload.hsk_band or "4"
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id FROM grammar_points WHERE hsk_band=? ORDER BY RANDOM() LIMIT 120", (band,))
        grammar_ids = [int(r["id"]) for r in cur.fetchall()]
        if not grammar_ids:
            raise HTTPException(status_code=400, detail="no grammar points for this band")

        config = {
            "question_count": int(payload.question_count or 20),
            "source": {"type":"vocab_ids", "vocab_ids": [], "grammar_ids": grammar_ids},
            "question_mix": [
                {"type":"grammar_choice","count":int(payload.question_count or 20)}
            ],
            "question_type_configs": {
                "grammar_choice": {"mode":"fill_blank", "option_pool":"connectors", "use_story_sentences": True}
            },
            "review_ratio": float(payload.review_ratio or 0.0)
        }
        tpl_id = _ensure_template(conn, f"Grammar Focus: HSK{band}", config)
        cur.execute("UPDATE quiz_template_configs SET config_json=? WHERE quiz_template_id=?",
                    (json.dumps(config, ensure_ascii=False), tpl_id))
        cur.execute("UPDATE quiz_templates SET question_count=? WHERE id=?", (int(payload.question_count or 20), tpl_id))
        conn.commit()

        out = generate_quiz(conn, scope="lesson", lesson_id=None, unit_id=None, user_id=user_id, quiz_template_id=tpl_id,
                           override_question_count=int(payload.question_count or 20),
                           review_ratio=float(payload.review_ratio or 0.0))
        return {"mode":"grammar", "hsk_band": band, **out}
