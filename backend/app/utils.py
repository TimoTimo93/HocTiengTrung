from typing import Any, Dict
import sqlite3

def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {k: row[k] for k in row.keys()}

def rows_to_dicts(rows):
    return [row_to_dict(r) for r in rows]
