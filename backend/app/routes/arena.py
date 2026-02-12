from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime
import json

from ..db import db_conn
from ..auth import get_current_user
from ..migrations import ensure_schema
from ..quiz_engine import generate_quiz
from ..gamification import log_xp

router = APIRouter(prefix="/arena", tags=["arena"])

def _uid(authorization: Optional[str]) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1

def _ensure_user(conn, user_id: int) -> None:
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE id=? LIMIT 1", (user_id,))
    if cur.fetchone():
        return
    cur.execute("""
        INSERT INTO users (id, username, email, password_hash, full_name)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, f"demo{user_id}", f"demo{user_id}@example.com", "", f"Demo User {user_id}"))

def _parse_level(hsk_band: Optional[str]) -> Optional[int]:
    if not hsk_band:
        return None
    s = str(hsk_band).strip().lower().replace("hsk", "").replace(" ", "")
    try:
        return int(s)
    except Exception:
        return None

def _pick_lesson_ids(conn, level: int, limit: int = 20) -> List[int]:
    cur = conn.cursor()
    cur.execute("SELECT id FROM lessons WHERE hsk_level=? ORDER BY id LIMIT ?", (level, limit))
    return [int(r[0]) for r in cur.fetchall()]

def _pick_vocab_ids(conn, level: int, limit: int = 300) -> List[int]:
    cur = conn.cursor()
    cur.execute("SELECT id FROM vocabulary WHERE hsk_level=? ORDER BY RANDOM() LIMIT ?", (level, limit))
    return [int(r[0]) for r in cur.fetchall()]

def _pick_grammar_ids(conn, level: int, limit: int = 120) -> List[int]:
    cur = conn.cursor()
    cur.execute("SELECT id FROM grammar_points WHERE hsk_level=? ORDER BY RANDOM() LIMIT ?", (level, limit))
    return [int(r[0]) for r in cur.fetchall()]

def _make_config(mode: str, lesson_ids: List[int], vocab_ids: List[int], grammar_ids: List[int], question_count: int) -> Dict[str, Any]:
    qc = int(question_count or 15)
    if mode == "vocab":
        mix = [
            {"type": "meaning_choice", "count": max(6, qc*6//10)},
            {"type": "pinyin_input", "count": max(2, qc*2//10)},
            {"type": "listening_choice", "count": qc - (max(6, qc*6//10) + max(2, qc*2//10))},
        ]
    elif mode == "grammar":
        gc = max(8, qc*7//10)
        mix = [
            {"type": "grammar_choice", "count": gc},
            {"type": "sentence_order", "count": qc - gc},
        ]
    else:
        # mixed
        mc = max(5, qc*4//10)
        gc = max(5, qc*4//10)
        so = qc - (mc+gc)
        mix = [
            {"type": "meaning_choice", "count": mc},
            {"type": "grammar_choice", "count": gc},
            {"type": "sentence_order", "count": so},
        ]
    return {
        "source": {
            "type": "vocab_ids",
            "lesson_ids": lesson_ids,
            "vocab_ids": vocab_ids,
            "grammar_ids": grammar_ids,
        },
        "question_mix": mix,
        "distractor_strategy": {
            "meaning_choice": {"strategy": "same_hsk", "k": 4},
            "grammar_choice": {"strategy": "pattern_distractors", "k": 4},
        }
    }

def _ensure_duel_template(conn, duel_id: int, level: int, mode: str, hsk_band: str, question_count: int) -> int:
    cur = conn.cursor()
    cur.execute("SELECT quiz_template_id, config_json FROM arena_duels WHERE id=? LIMIT 1", (duel_id,))
    row = cur.fetchone()
    if row and row[0]:
        return int(row[0])

    lesson_ids = _pick_lesson_ids(conn, level, limit=25)
    vocab_ids = _pick_vocab_ids(conn, level, limit=350)
    grammar_ids = _pick_grammar_ids(conn, level, limit=160) if mode != "vocab" else _pick_grammar_ids(conn, level, limit=80)
    cfg = _make_config(mode, lesson_ids, vocab_ids, grammar_ids, question_count)

    # create quiz template
    cur.execute("""
        INSERT INTO quiz_templates (name, description, quiz_type, question_count, time_limit, hsk_level, category, is_active)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
    """, (f"Arena Duel {duel_id}", f"Arena {mode} {hsk_band}", "arena", int(question_count or 15), 0, level, "arena"))
    qt_id = int(cur.lastrowid)

    cur.execute("""
        INSERT INTO quiz_template_configs (quiz_template_id, lesson_id, unit_id, config_json)
        VALUES (?, NULL, NULL, ?)
    """, (qt_id, json.dumps(cfg, ensure_ascii=False)))

    cur.execute("UPDATE arena_duels SET config_json=?, quiz_template_id=? WHERE id=?",
                (json.dumps(cfg, ensure_ascii=False), qt_id, duel_id))
    return qt_id

def _freeze_questions(conn, duel_id: int, quiz_template_id: int) -> Dict[str, Any]:
    cur = conn.cursor()
    cur.execute("SELECT questions_json FROM arena_duel_question_sets WHERE duel_id=? LIMIT 1", (duel_id,))
    row = cur.fetchone()
    if row:
        return json.loads(row[0])
    quiz = generate_quiz(conn, scope="quiz_template", lesson_id=None, unit_id=None, user_id=None, quiz_template_id=quiz_template_id, override_question_count=None, review_ratio=0.0)
    cur.execute("INSERT OR REPLACE INTO arena_duel_question_sets (duel_id, questions_json, created_at) VALUES (?, ?, ?)",
                (duel_id, json.dumps(quiz, ensure_ascii=False), datetime.utcnow().isoformat()))
    return quiz

class JoinPayload(BaseModel):
    mode: str = "mixed"   # vocab|grammar|mixed
    hsk_band: str = "4"   # 1..9
    question_count: int = 15

@router.post("/join")
def join(payload: JoinPayload, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    mode = (payload.mode or "mixed").strip().lower()
    if mode not in ("vocab", "grammar", "mixed"):
        mode = "mixed"
    hsk_band = str(payload.hsk_band or "4").strip()
    level = _parse_level(hsk_band) or 4
    qn = int(payload.question_count or 15)

    with db_conn() as conn:
        ensure_schema(conn)
        _ensure_user(conn, user_id)
        cur = conn.cursor()

        # find open duel with 1 player
        cur.execute("""
            SELECT d.id
            FROM arena_duels d
            LEFT JOIN arena_duel_players p ON p.duel_id = d.id
            WHERE d.status='open' AND d.mode=? AND COALESCE(d.hsk_band,'')=? 
            GROUP BY d.id
            HAVING COUNT(p.id) = 1
            ORDER BY d.id ASC
            LIMIT 1
        """, (mode, hsk_band))
        row = cur.fetchone()

        if row:
            duel_id = int(row[0])
            # join as second player
            cur.execute("INSERT OR IGNORE INTO arena_duel_players (duel_id, user_id, joined_at) VALUES (?, ?, ?)",
                        (duel_id, user_id, datetime.utcnow().isoformat()))
            # ensure template/config and freeze questions
            qt_id = _ensure_duel_template(conn, duel_id, level, mode, hsk_band, qn)
            _freeze_questions(conn, duel_id, qt_id)
            cur.execute("UPDATE arena_duels SET status='matched' WHERE id=?", (duel_id,))
            conn.commit()
            return {"duel_id": duel_id, "status": "matched"}

        # create new duel
        cur.execute("INSERT INTO arena_duels (created_at, status, mode, hsk_band, question_count) VALUES (?, 'open', ?, ?, ?)",
                    (datetime.utcnow().isoformat(), mode, hsk_band, qn))
        duel_id = int(cur.lastrowid)
        cur.execute("INSERT INTO arena_duel_players (duel_id, user_id, joined_at) VALUES (?, ?, ?)",
                    (duel_id, user_id, datetime.utcnow().isoformat()))
        # create template/config now so duel is stable
        _ensure_duel_template(conn, duel_id, level, mode, hsk_band, qn)
        conn.commit()
        return {"duel_id": duel_id, "status": "open"}

@router.get("/duel/{duel_id}/status")
def duel_status(duel_id: int) -> Dict[str, Any]:
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT id, status, mode, hsk_band, question_count FROM arena_duels WHERE id=? LIMIT 1", (duel_id,))
        d = cur.fetchone()
        if not d:
            raise HTTPException(status_code=404, detail="duel not found")
        cur.execute("SELECT COUNT(*) AS c, SUM(CASE WHEN quiz_result_id IS NOT NULL THEN 1 ELSE 0 END) AS done FROM arena_duel_players WHERE duel_id=?", (duel_id,))
        r = cur.fetchone()
        return {"duel": dict(d), "players": int(r["c"] or 0), "completed_players": int(r["done"] or 0)}

@router.get("/duel/{duel_id}/quiz")
def duel_quiz(duel_id: int) -> Dict[str, Any]:
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT id, status, quiz_template_id FROM arena_duels WHERE id=? LIMIT 1", (duel_id,))
        d = cur.fetchone()
        if not d:
            raise HTTPException(status_code=404, detail="duel not found")
        if str(d["status"]) not in ("matched", "completed"):
            raise HTTPException(status_code=400, detail="duel not matched yet")
        qt_id = int(d["quiz_template_id"] or 0)
        if not qt_id:
            raise HTTPException(status_code=500, detail="duel missing quiz_template_id")
        quiz = _freeze_questions(conn, duel_id, qt_id)
        return quiz

class CompletePayload(BaseModel):
    quiz_result_id: int
    score: int
    correct_answers: int
    total_questions: int

@router.post("/duel/{duel_id}/complete")
def complete_duel(duel_id: int, payload: CompletePayload, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        _ensure_user(conn, user_id)
        cur = conn.cursor()
        cur.execute("SELECT status FROM arena_duels WHERE id=? LIMIT 1", (duel_id,))
        d = cur.fetchone()
        if not d:
            raise HTTPException(status_code=404, detail="duel not found")
        cur.execute("UPDATE arena_duel_players SET score=?, quiz_result_id=? WHERE duel_id=? AND user_id=?",
                    (int(payload.score or 0), int(payload.quiz_result_id), duel_id, user_id))

        # if both players completed -> resolve winner and award XP
        cur.execute("SELECT user_id, score, quiz_result_id FROM arena_duel_players WHERE duel_id=?", (duel_id,))
        players = [dict(r) for r in cur.fetchall()]
        done = [p for p in players if p.get("quiz_result_id")]
        if len(done) >= 2:
            cur.execute("UPDATE arena_duels SET status='completed' WHERE id=?", (duel_id,))
            # award XP: winner 120, loser 60 (ties both 90)
            done_sorted = sorted(done, key=lambda x: int(x.get("score") or 0), reverse=True)
            s1 = int(done_sorted[0]["score"] or 0)
            s2 = int(done_sorted[1]["score"] or 0)
            if s1 == s2:
                awards = {int(done_sorted[0]["user_id"]): 90, int(done_sorted[1]["user_id"]): 90}
            else:
                awards = {int(done_sorted[0]["user_id"]): 120, int(done_sorted[1]["user_id"]): 60}
            for uid, xp in awards.items():
                cur.execute("UPDATE users SET total_xp = COALESCE(total_xp,0) + ? WHERE id=?", (xp, uid))
                try:
                    log_xp(conn, uid, xp, source="arena", meta={"duel_id": duel_id, "result": "win" if uid==done_sorted[0]["user_id"] else "lose"})
                except Exception:
                    pass
            conn.commit()
            return {"saved": True, "status": "completed", "awards": awards, "players": done_sorted}

        conn.commit()
        return {"saved": True, "status": "matched"}
