from fastapi import APIRouter, Query, Header
from pydantic import BaseModel
from ..db import db_conn
from ..utils import rows_to_dicts
from ..auth import get_current_user
from ..migrations import ensure_schema

router = APIRouter(prefix="/vocab", tags=["vocab"])

class FavoritePayload(BaseModel):
    vocabulary_id: int

def _uid(authorization: str | None) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1


@router.get("/hsk/{level}")
def vocab_by_hsk(level: int, limit: int = 200, offset: int = 0):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, simplified, traditional, pinyin, vietnamese_meaning, word_type, image_url, audio_url, category
            FROM vocabulary
            WHERE hsk_level = ?
            ORDER BY frequency_rank ASC, id ASC
            LIMIT ? OFFSET ?
        """, (level, limit, offset))
        return rows_to_dicts(cur.fetchall())

@router.get("/topics")
def list_topics():
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT category, COUNT(*) as count
            FROM vocabulary
            WHERE category IS NOT NULL AND length(category) > 0
            GROUP BY category
            ORDER BY count DESC, category ASC
        """)
        return rows_to_dicts(cur.fetchall())

@router.get("/topic/{topic}")
def vocab_by_topic(topic: str, limit: int = 200, offset: int = 0):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, simplified, traditional, pinyin, vietnamese_meaning, word_type, image_url, audio_url, category
            FROM vocabulary
            WHERE category = ?
            ORDER BY frequency_rank ASC, id ASC
            LIMIT ? OFFSET ?
        """, (topic, limit, offset))
        return rows_to_dicts(cur.fetchall())

@router.get("/by-domain/{domain_code}")
def vocab_by_domain(domain_code: str, limit: int = 200, offset: int = 0):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT v.id, v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.word_type, v.image_url, v.audio_url
            FROM vocab_domains vd
            JOIN domains d ON d.id = vd.domain_id
            JOIN vocabulary v ON v.id = vd.vocabulary_id
            WHERE d.code = ?
            ORDER BY v.frequency_rank ASC, v.id ASC
            LIMIT ? OFFSET ?
        """, (domain_code, limit, offset))
        return rows_to_dicts(cur.fetchall())


@router.get("/favorites/me")
def my_favorites(authorization: str | None = Header(default=None), limit: int = 200, offset: int = 0):
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("""
            SELECT v.id, v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.word_type,
                   v.image_url, v.audio_url, v.category, v.hsk_level, v.hsk_band
            FROM user_favorites f
            JOIN vocabulary v ON v.id = f.vocabulary_id
            WHERE f.user_id = ?
            ORDER BY f.created_at DESC, f.id DESC
            LIMIT ? OFFSET ?
        """, (user_id, limit, offset))
        return rows_to_dicts(cur.fetchall())

@router.post("/favorites/add")
def add_favorite(payload: FavoritePayload, authorization: str | None = Header(default=None)):
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("""
            INSERT OR IGNORE INTO user_favorites (user_id, vocabulary_id, created_at)
            VALUES (?, ?, datetime('now'))
        """, (user_id, payload.vocabulary_id))
        conn.commit()
        return {"saved": True}

@router.post("/favorites/remove")
def remove_favorite(payload: FavoritePayload, authorization: str | None = Header(default=None)):
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("DELETE FROM user_favorites WHERE user_id=? AND vocabulary_id=?", (user_id, payload.vocabulary_id))
        conn.commit()
        return {"deleted": True}

@router.get("/favorites/has")
def has_favorite(vocabulary_id: int, authorization: str | None = Header(default=None)):
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM user_favorites WHERE user_id=? AND vocabulary_id=? LIMIT 1", (user_id, vocabulary_id))
        return {"favorite": True if cur.fetchone() else False}
