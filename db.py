from pathlib import Path
import sqlite3
from datetime import date, timedelta

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = str(DATA_DIR / "german.db")

EASE_FLOOR = 1.3


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS vocabulary (
                id          INTEGER PRIMARY KEY,
                word        TEXT UNIQUE NOT NULL,
                translation TEXT NOT NULL,
                example     TEXT NOT NULL DEFAULT '',
                source      TEXT NOT NULL,
                added_date  TEXT NOT NULL,
                interval    REAL NOT NULL DEFAULT 1.0,
                ease        REAL NOT NULL DEFAULT 2.5,
                due_date    TEXT NOT NULL,
                reviews     INTEGER NOT NULL DEFAULT 0
            )
        """)
