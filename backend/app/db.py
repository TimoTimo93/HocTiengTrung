import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[1]  # backend/
_DEFAULT_DB = _BACKEND_ROOT / "data" / "learning_data.db"

def _db_path_from_url(database_url: str) -> str:
    """
    Supports:
      - sqlite:///./data/learning_data.db
      - sqlite:////absolute/path.db
    """
    if not database_url.startswith("sqlite://"):
        raise ValueError("Only sqlite:// DATABASE_URL is supported in this starter.")
    path = database_url.replace("sqlite://", "", 1)

    # absolute path
    if path.startswith("/"):
        return path

    # relative path: resolve relative to backend root (not process cwd)
    rel = path[2:] if path.startswith("./") else path
    return str((_BACKEND_ROOT / rel).resolve())

def get_db_path() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        return str(_DEFAULT_DB)
    return _db_path_from_url(url)

@contextmanager
def db_conn():
    path = get_db_path()
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
