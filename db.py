import math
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


def compute_srs(interval: float, ease: float, rating: str) -> tuple[float, float, str]:
    """Return (new_interval, new_ease, new_due_date) for a given rating."""
    if rating == "again":
        new_interval = 1.0
        new_ease = max(EASE_FLOOR, ease - 0.2)
    elif rating == "hard":
        new_interval = interval * 1.2
        new_ease = max(EASE_FLOOR, ease - 0.15)
    elif rating == "easy":
        new_interval = interval * ease
        new_ease = ease + 0.1
    else:
        raise ValueError(f"Unknown rating: {rating!r}")
    new_interval = min(new_interval, 365.0)
    new_due_date = (date.today() + timedelta(days=math.ceil(new_interval))).isoformat()
    return new_interval, new_ease, new_due_date


def update_review(word_id: int, rating: str) -> bool:
    """Apply SRS update for a rating. Returns True on success, False if word not found."""
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("SELECT interval, ease FROM vocabulary WHERE id = ?", (word_id,))
        row = cur.fetchone()
        if row is None:
            return False
        interval, ease = row
        new_interval, new_ease, new_due_date = compute_srs(interval, ease, rating)
        cur.execute(
            "UPDATE vocabulary SET interval = ?, ease = ?, due_date = ?, reviews = reviews + 1 WHERE id = ?",
            (new_interval, new_ease, new_due_date, word_id),
        )
        return True
