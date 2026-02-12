from fastapi import APIRouter, Query, Header, HTTPException
from ..db import db_conn
from ..utils import rows_to_dicts, row_to_dict
from ..auth import get_current_user
from ..migrations import ensure_schema

router = APIRouter(prefix="/dictionary", tags=["dictionary"])


def _uid(authorization: str | None) -> int:
    u = get_current_user(authorization)
    return int(u["id"]) if u else 1


@router.get("/search")
def search_dictionary(q: str = Query(..., min_length=1), limit: int = 50):
    q_like = f"%{q.strip()}%"
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, simplified, traditional, pinyin, vietnamese_meaning, sino_vietnamese, hsk_level, word_type,
                   image_url, audio_url, example_sentence, example_translation, category
            FROM vocabulary
            WHERE simplified LIKE ? OR traditional LIKE ? OR pinyin LIKE ?
               OR vietnamese_meaning LIKE ? OR sino_vietnamese LIKE ?
            ORDER BY hsk_level ASC, frequency_rank ASC
            LIMIT ?
        """, (q_like, q_like, q_like, q_like, q_like, limit))
        return rows_to_dicts(cur.fetchall())


@router.get("/entry/{vocab_id}")
def dictionary_entry(vocab_id: int, authorization: str | None = Header(default=None)):
    user_id = _uid(authorization)
    with db_conn() as conn:
        ensure_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT * FROM vocabulary WHERE id=? LIMIT 1", (vocab_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Not found")
        v = row_to_dict(row)

        # domains
        domains = []
        try:
            cur.execute("""
                SELECT d.id, d.code, d.name_vi, d.name_zh
                FROM vocab_domains vd
                JOIN domains d ON d.id = vd.domain_id
                WHERE vd.vocabulary_id=?
                ORDER BY d.id
            """, (vocab_id,))
            domains = rows_to_dicts(cur.fetchall())
        except Exception:
            domains = []

        # favorite
        fav = False
        try:
            cur.execute("SELECT 1 FROM user_favorites WHERE user_id=? AND vocabulary_id=? LIMIT 1", (user_id, vocab_id))
            fav = True if cur.fetchone() else False
        except Exception:
            fav = False

        # related: same category (top 12)
        related = []
        try:
            cat = v.get("category")
            if cat:
                cur.execute("""
                    SELECT id, simplified, traditional, pinyin, vietnamese_meaning, word_type, image_url, audio_url, hsk_level, hsk_band, category
                    FROM vocabulary
                    WHERE category = ? AND id != ?
                    ORDER BY frequency_rank ASC, id ASC
                    LIMIT 12
                """, (cat, vocab_id))
                related = rows_to_dicts(cur.fetchall())
        except Exception:
            related = []

        return {"entry": v, "domains": domains, "favorite": fav, "related": related}
