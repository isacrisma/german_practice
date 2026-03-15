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


def add_word(word: str, translation: str, example: str, source: str) -> bool:
    """Insert a word. Returns True if inserted, False if duplicate."""
    today = date.today().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(
            """INSERT OR IGNORE INTO vocabulary
               (word, translation, example, source, added_date, interval, ease, due_date, reviews)
               VALUES (?, ?, ?, ?, ?, 1.0, 2.5, ?, 0)""",
            (word, translation, example, source, today, today),
        )
        return cur.rowcount == 1


def get_due_words() -> list[dict]:
    """Return all vocabulary rows with due_date <= today, ordered by due_date ASC, id ASC."""
    today = date.today().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM vocabulary WHERE due_date <= ? ORDER BY due_date ASC, id ASC",
            (today,),
        )
        return [dict(row) for row in cur.fetchall()]
