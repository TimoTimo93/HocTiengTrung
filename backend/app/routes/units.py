from fastapi import APIRouter
from ..db import db_conn
from ..utils import rows_to_dicts

router = APIRouter(prefix="/units", tags=["units"])

@router.get("/{unit_id}/skills")
def unit_skills(unit_id: int):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, skill_num, skill_type, lesson_id, title, description, quiz_template_id, order_num
            FROM unit_skills
            WHERE unit_id=?
            ORDER BY skill_num
        """, (unit_id,))
        return rows_to_dicts(cur.fetchall())
