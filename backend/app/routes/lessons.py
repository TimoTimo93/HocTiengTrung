from fastapi import APIRouter, HTTPException
from ..db import db_conn
from ..utils import rows_to_dicts, row_to_dict

router = APIRouter(prefix="/lessons", tags=["lessons"])

@router.get("/search")
def search_lessons(q: str = "", limit: int = 20):
    with db_conn() as conn:
        cur = conn.cursor()
        q2 = f"%{(q or '').strip()}%"
        cur.execute("""
            SELECT id, title, hsk_level, order_num as lesson_num, description
            FROM lessons
            WHERE title LIKE ? OR description LIKE ?
            ORDER BY hsk_level ASC, order_num ASC
            LIMIT ?
        """, (q2, q2, limit))
        return rows_to_dicts(cur.fetchall())




@router.get("/by-hsk/{level}")
def lessons_by_hsk(level: int, limit: int = 200):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, title, hsk_level, order_num as lesson_num, description
            FROM lessons
            WHERE hsk_level=?
            ORDER BY order_num ASC
            LIMIT ?
        """, (level, limit))
        return rows_to_dicts(cur.fetchall())

@router.get("/{lesson_id}")

def get_lesson(lesson_id: int):
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM lessons WHERE id=?", (lesson_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Lesson not found")
        return row_to_dict(row)

@router.get("/{lesson_id}/content")
def get_lesson_content(lesson_id: int):
    with db_conn() as conn:
        cur = conn.cursor()

        cur.execute("SELECT * FROM lessons WHERE id=?", (lesson_id,))
        lesson = cur.fetchone()
        if not lesson:
            raise HTTPException(status_code=404, detail="Lesson not found")

        # domains (if table exists)
        domains = []
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lesson_domains'")
        if cur.fetchone():
            cur.execute("""
                SELECT d.id, d.code, d.name_vi, d.name_zh
                FROM lesson_domains ld
                JOIN domains d ON d.id = ld.domain_id
                WHERE ld.lesson_id=?
                ORDER BY d.id
            """, (lesson_id,))
            domains = rows_to_dicts(cur.fetchall())

        # vocab in lesson
        cur.execute("""
            SELECT v.id, v.simplified, v.traditional, v.pinyin, v.vietnamese_meaning, v.sino_vietnamese,
                   v.word_type, v.image_url, v.audio_url, v.example_sentence, v.example_translation, v.category
            FROM lesson_vocabulary lv
            JOIN vocabulary v ON v.id = lv.vocabulary_id
            WHERE lv.lesson_id=?
            ORDER BY lv.order_num
        """, (lesson_id,))
        vocab = rows_to_dicts(cur.fetchall())

        # grammar in lesson
        cur.execute("""
            SELECT gp.id, gp.code, gp.name_vi, gp.pattern, gp.explanation_vi, gp.hsk_band, gp.difficulty_level
            FROM lesson_grammar lg
            JOIN grammar_points gp ON gp.id = lg.grammar_id
            WHERE lg.lesson_id=?
            ORDER BY gp.id
        """, (lesson_id,))
        grammar_points = rows_to_dicts(cur.fetchall())

        # micro stories
        cur.execute("""
            SELECT ms.id, ms.title_vi, ms.title_zh, ms.chinese_text, ms.pinyin, ms.vietnamese_text, ms.audio_url
            FROM lesson_micro_stories lms
            JOIN micro_stories ms ON ms.id = lms.story_id
            WHERE lms.lesson_id=?
            ORDER BY lms.position
        """, (lesson_id,))
        micro_stories = rows_to_dicts(cur.fetchall())

        # culture notes
        cur.execute("""
            SELECT id, title_vi, chinese_example, pinyin_example, vietnamese_note
            FROM lesson_culture_notes
            WHERE lesson_id=?
            ORDER BY id
        """, (lesson_id,))
        culture_notes = rows_to_dicts(cur.fetchall())


        # dialogues (conversations + lines) if mapping exists
        dialogues = []
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lesson_conversations'")
        if cur.fetchone():
            cur.execute("""
                SELECT c.*
                FROM lesson_conversations lc
                JOIN conversations c ON c.id = lc.conversation_id
                WHERE lc.lesson_id=?
                ORDER BY lc.position ASC, c.id ASC
            """, (lesson_id,))
            convs = rows_to_dicts(cur.fetchall())
            for c in convs:
                cur.execute("""
                    SELECT id, line_order, speaker, chinese_text, pinyin, vietnamese_text, audio_url
                    FROM dialog_lines
                    WHERE conversation_id=?
                    ORDER BY line_order ASC
                """, (c["id"],))
                lines = rows_to_dicts(cur.fetchall())
                dialogues.append({"conversation": c, "lines": lines})

        return {
            "lesson": row_to_dict(lesson),
            "domains": domains,
            "vocabulary": vocab,
            "grammar_points": grammar_points,
            "micro_stories": micro_stories,
            "culture_notes": culture_notes,
            "dialogues": dialogues,
        }
