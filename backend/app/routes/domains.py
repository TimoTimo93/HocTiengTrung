from fastapi import APIRouter, Query
from ..db import db_conn
from ..utils import rows_to_dicts

router = APIRouter(prefix="/domains", tags=["domains"])

@router.get("")
def list_domains():
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, code, name_vi, name_zh, description_vi, parent_id FROM domains ORDER BY id")
        return rows_to_dicts(cur.fetchall())

@router.get("/{code}/lessons")
def lessons_by_domain(code: str, hsk_min: int = 1, hsk_max: int = 9):
    with db_conn() as conn:
        cur = conn.cursor()
        # if lesson_domains table exists, use it. Otherwise fallback to none.
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lesson_domains'")
        if not cur.fetchone():
            return []
        cur.execute("""
            SELECT l.id, l.title, l.hsk_level, l.category, l.order_num
            FROM lesson_domains ld
            JOIN domains d ON d.id = ld.domain_id
            JOIN lessons l ON l.id = ld.lesson_id
            WHERE d.code=? AND l.hsk_level BETWEEN ? AND ?
            ORDER BY l.hsk_level, l.order_num
        """, (code, hsk_min, hsk_max))
        return rows_to_dicts(cur.fetchall())
