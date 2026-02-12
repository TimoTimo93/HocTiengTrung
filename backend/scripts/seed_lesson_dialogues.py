"""Seed lesson_conversations + generated dialogues.

This script creates one conversation per lesson and maps it via lesson_conversations.
HSK1–6: builds from lesson micro-story (if present), plus light greeting/closing.
HSK7–9: generates a professional-style dialogue using lesson domains + vocab.

Run:
  python scripts/seed_lesson_dialogues.py data/learning_data.db
"""

import re, random, sqlite3, sys
from typing import List, Tuple

def split_zh_sentences(text: str) -> List[str]:
    if not text:
        return []
    t = re.sub(r"\s+", " ", text.strip())
    parts = re.split(r"[。！？!?]+", t)
    out: List[str] = []
    for p in parts:
        p = p.strip()
        if not p:
            continue
        p = re.sub(r"[，,;；:：]+$", "", p).strip()
        if p:
            out.append(p)
    return out

def ensure_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS lesson_conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lesson_id INTEGER NOT NULL,
        conversation_id INTEGER NOT NULL,
        position INTEGER DEFAULT 1
    )""")
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_lc_lesson_conv ON lesson_conversations(lesson_id, conversation_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_lc_lesson ON lesson_conversations(lesson_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_dl_conv_order ON dialog_lines(conversation_id, line_order)")
    conn.commit()

def pick_vocab_words(cur, lesson_id: int, k: int = 10) -> List[str]:
    cur.execute("""SELECT v.simplified
        FROM lesson_vocabulary lv JOIN vocabulary v ON v.id=lv.vocabulary_id
        WHERE lv.lesson_id=?
        ORDER BY lv.order_num
        LIMIT ?""", (lesson_id, k))
    return [(r[0] or "").strip() for r in cur.fetchall() if (r[0] or "").strip()]

def get_domains(cur, lesson_id: int):
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lesson_domains'")
    if not cur.fetchone():
        return []
    cur.execute("""SELECT d.name_vi, d.name_zh
                   FROM lesson_domains ld JOIN domains d ON d.id=ld.domain_id
                   WHERE ld.lesson_id=? ORDER BY d.id LIMIT 1""", (lesson_id,))
    r = cur.fetchone()
    if not r:
        return []
    return [{"name_vi": r[0], "name_zh": r[1]}]

def make_dialogue(cur, lesson_id: int, hsk_level: int, order_num: int, title: str):
    domains = get_domains(cur, lesson_id)
    topic_vi = domains[0]["name_vi"] if domains else "Giao tiếp"
    topic_zh = domains[0]["name_zh"] if domains and domains[0].get("name_zh") else "专题"
    vocab = pick_vocab_words(cur, lesson_id, k=10)

    def W(i, fallback):
        return vocab[i] if i < len(vocab) else fallback

    # base greeting
    lines: List[Tuple[str,str]] = []
    if hsk_level == 1:
        lines += [("A","你好！"),("B","你好！")]
    elif hsk_level == 2:
        lines += [("A","你吃了吗？"),("B","吃了。你呢？")]
    elif hsk_level == 3:
        lines += [("A","最近怎么样？"),("B","还不错。")]
    else:
        lines += [("A","我们聊一下今天的安排。"),("B","好，你说。")]

    # story-based
    story_sentences: List[str] = []
    if hsk_level <= 6:
        cur.execute("""SELECT ms.chinese_text
            FROM lesson_micro_stories lms JOIN micro_stories ms ON ms.id=lms.story_id
            WHERE lms.lesson_id=? LIMIT 1""", (lesson_id,))
        r = cur.fetchone()
        if r and r[0]:
            story_sentences = split_zh_sentences(r[0])

    for s in story_sentences[:6]:
        spk = "A" if (len(lines) % 2 == 0) else "B"
        lines.append((spk, s + "。"))

    if hsk_level >= 7:
        lines = [
            ("A", f"我们今天讨论一下{topic_zh}相关的方案。" ),
            ("B", f"好的。因为{W(0,'需求')}越来越明确，所以我们需要尽快推进。" ),
            ("A", f"尽管时间紧，但是我们可以把{W(1,'关键点')}先梳理出来。" ),
            ("B", f"如果你同意，我就联系{W(2,'相关方')}确认细节。" ),
            ("A", f"另外，这个流程被{W(3,'团队')}反复验证过，风险可控。" ),
            ("B", f"连{W(4,'客户')}都认可这个方向，我们可以直接落地。" ),
            ("A", f"那就按这个执行：今天下班前把{W(5,'报告')}发给我。" ),
            ("B", "没问题，我马上处理。" ),
        ]

    # fill if too short
    if len(lines) < 10:
        templates = [
            "这是什么？这是{w}。",
            "你有{w}吗？我有{w}。",
            "我想要{w}。",
            "我们去{w}吧。",
            "如果需要{w}，我就马上处理。",
        ]
        for i in range(10 - len(lines)):
            w = W(i, topic_zh)
            spk = "A" if (len(lines) % 2 == 0) else "B"
            sent = random.choice(templates).format(w=w)
            if not sent.endswith("。"):
                sent += "。"
            lines.append((spk, sent))

    # closing
    if hsk_level <= 2:
        lines += [("A","好，再见！"),("B","再见！")]
    else:
        lines += [("A","那就这样，辛苦了。"),("B","没问题，我马上去做。")]

    if len(lines) > 12:
        lines = lines[:12]

    return {
        "title": f"HSK{hsk_level} Bài {order_num} • Hội thoại ({topic_vi})",
        "description": f"Hội thoại luyện phản xạ cho {title} – chủ đề: {topic_vi}.",
        "scenario": topic_vi,
        "difficulty_level": max(1, min(5, hsk_level)),
        "hsk_level": hsk_level,
        "lines": lines,
    }

def main(db_path: str):
    conn = sqlite3.connect(db_path)
    ensure_schema(conn)
    cur = conn.cursor()
    cur.execute("SELECT id, title, hsk_level, order_num FROM lessons ORDER BY hsk_level, order_num")
    lessons = cur.fetchall()

    made = 0
    for (lesson_id, title, hsk_level, order_num) in lessons:
        cur.execute("SELECT 1 FROM lesson_conversations WHERE lesson_id=? LIMIT 1", (lesson_id,))
        if cur.fetchone():
            continue
        d = make_dialogue(cur, lesson_id, int(hsk_level), int(order_num or 0), title or f"Lesson {lesson_id}")
        cur.execute("""INSERT INTO conversations (title, description, scenario, difficulty_level, hsk_level, duration_seconds, audio_url, thumbnail_url)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (d["title"], d["description"], d["scenario"], d["difficulty_level"], d["hsk_level"], None, None, None))
        conv_id = cur.lastrowid
        for i, (spk, zh) in enumerate(d["lines"], start=1):
            cur.execute("""INSERT INTO dialog_lines (conversation_id, line_order, speaker, chinese_text, pinyin, vietnamese_text, audio_url)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (conv_id, i, spk, zh, None, None, None))
        cur.execute("INSERT INTO lesson_conversations (lesson_id, conversation_id, position) VALUES (?, ?, 1)", (lesson_id, conv_id))
        made += 1

    conn.commit()
    print(f"Seeded {made} lesson dialogues.")
    conn.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/seed_lesson_dialogues.py path/to/db")
        raise SystemExit(2)
    main(sys.argv[1])
