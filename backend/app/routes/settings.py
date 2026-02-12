from fastapi import APIRouter, Header
from pydantic import BaseModel
from ..db import db_conn
from ..utils import row_to_dict
from ..auth import get_current_user

router = APIRouter(prefix="/settings", tags=["settings"])

def _ensure_user_settings_schema(conn) -> None:
    """Add UI/UX preference columns if missing (safe, idempotent)."""
    cur = conn.cursor()
    cur.execute("PRAGMA table_info(user_settings)")
    cols = {r[1] for r in cur.fetchall()}  # name at index 1
    desired = {
        "show_pinyin": "INTEGER DEFAULT 1",
        "script": "TEXT DEFAULT 'simplified'",
        "tts_rate": "REAL DEFAULT 1.0",
        "voice": "TEXT DEFAULT 'default'",
        "sound_fx": "INTEGER DEFAULT 1",
        "audio_speed": "REAL DEFAULT 1.0",
        "vocab_view": "TEXT DEFAULT 'grid'",
        "srs_mix_ratio": "REAL DEFAULT 0.2",
    }
    for name, ddl in desired.items():
        if name not in cols:
            cur.execute(f"ALTER TABLE user_settings ADD COLUMN {name} {ddl}")


class SettingsUpdate(BaseModel):
    show_pinyin: bool | None = None
    script: str | None = None
    tts_rate: float | None = None
    voice: str | None = None
    sound_fx: bool | None = None
    audio_speed: float | None = None
    vocab_view: str | None = None
    srs_mix_ratio: float | None = None

    daily_goal_words: int | None = None
    daily_goal_time: int | None = None
    notification_enabled: bool | None = None
    reminder_time: str | None = None
    theme: str | None = None
    language: str | None = None

@router.get("/user/{user_id}")
def get_user_settings(user_id: int):
    with db_conn() as conn:
        _ensure_user_settings_schema(conn)
        cur = conn.cursor()
        cur.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,))
        row = cur.fetchone()
        if not row:
            # create default
            cur.execute("INSERT INTO user_settings (user_id) VALUES (?)", (user_id,))
            conn.commit()
            cur.execute("SELECT * FROM user_settings WHERE user_id=?", (user_id,))
            row = cur.fetchone()
        return row_to_dict(row)

@router.put("/user/{user_id}")
def update_user_settings(user_id: int, payload: SettingsUpdate):
    with db_conn() as conn:
        _ensure_user_settings_schema(conn)
        cur = conn.cursor()
        fields = {k: v for k, v in payload.model_dump().items() if v is not None}
        bool_cols = {"notification_enabled","show_pinyin","sound_fx"}
        for k in list(fields.keys()):
            if k in bool_cols and fields[k] is not None:
                fields[k] = 1 if bool(fields[k]) else 0

        if not fields:
            return get_user_settings(user_id)
        sets = ", ".join([f"{k}=?" for k in fields.keys()])
        values = list(fields.values()) + [user_id]
        cur.execute(f"UPDATE user_settings SET {sets} WHERE user_id=?", values)
        conn.commit()
        return get_user_settings(user_id)


@router.get("/me")
def get_my_settings(authorization: str | None = Header(default=None)):
    u = get_current_user(authorization)
    user_id = int(u["id"]) if u else 1
    return get_user_settings(user_id)

@router.put("/me")
def update_my_settings(payload: SettingsUpdate, authorization: str | None = Header(default=None)):
    u = get_current_user(authorization)
    user_id = int(u["id"]) if u else 1
    return update_user_settings(user_id, payload)
