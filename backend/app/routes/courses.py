from fastapi import APIRouter, HTTPException
from ..db import db_conn
from ..utils import rows_to_dicts, row_to_dict

router = APIRouter(prefix="/courses", tags=["courses"])

@router.get("")
def list_courses():
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, code, name, description, hsk_level, total_units, total_skills FROM courses ORDER BY hsk_level")
        return rows_to_dicts(cur.fetchall())

@router.get("/{code}/units")
def list_units(code: str):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, hsk_level FROM courses WHERE code = ?", (code,))
        course = cur.fetchone()
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")
        cur.execute("""
            SELECT id, unit_num, title, description, checkpoint_quiz_template_id
            FROM course_units
            WHERE course_id = (SELECT id FROM courses WHERE code=?)
            ORDER BY unit_num
        """, (code,))
        return rows_to_dicts(cur.fetchall())
