from fastapi import APIRouter, Query
from ..db import db_conn
from ..utils import rows_to_dicts

router = APIRouter(prefix="/chengyu", tags=["chengyu"])

@router.get("/search")
def search_chengyu(q: str = Query(..., min_length=1), limit: int = 50):
    q_like = f"%{q.strip()}%"
    with db_conn() as conn:
        cur = conn.cursor()
        # Try common column names (schema may vary). We'll introspect columns.
        cur.execute("PRAGMA table_info(chengyu)")
        cols = [r[1] for r in cur.fetchall()]
        # best-effort fields
        text_col = "chengyu" if "chengyu" in cols else ("text" if "text" in cols else cols[0])
        pinyin_col = "pinyin" if "pinyin" in cols else None
        meaning_col = "meaning_vi" if "meaning_vi" in cols else ("meaning" if "meaning" in cols else None)

        select_cols = ["id"]
        if text_col: select_cols.append(f"{text_col} as chengyu")
        if pinyin_col: select_cols.append(pinyin_col)
        if meaning_col: select_cols.append(f"{meaning_col} as meaning")
        # add example or explanation if exists
        if "explanation_vi" in cols: select_cols.append("explanation_vi")
        if "example_zh" in cols: select_cols.append("example_zh")
        if "example_vi" in cols: select_cols.append("example_vi")

        where_parts = [f"{text_col} LIKE ?"]
        params = [q_like]
        if pinyin_col:
            where_parts.append(f"{pinyin_col} LIKE ?")
            params.append(q_like)
        if meaning_col:
            where_parts.append(f"{meaning_col} LIKE ?")
            params.append(q_like)

        sql = f"SELECT {', '.join(select_cols)} FROM chengyu WHERE {' OR '.join(where_parts)} LIMIT ?"
        params.append(limit)
        cur.execute(sql, tuple(params))
        return rows_to_dicts(cur.fetchall())
