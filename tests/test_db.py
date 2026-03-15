import sqlite3
from datetime import date, timedelta
import pytest
import db


@pytest.fixture
def test_db(tmp_path, monkeypatch):
    """Redirect db.DB_PATH to a temp file and init the schema."""
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    yield


def test_init_db_creates_vocabulary_table(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='vocabulary'")
    assert cur.fetchone() is not None
    conn.close()


def test_init_db_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.init_db()  # Should not raise


def test_add_word_returns_true_on_insert(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    result = db.add_word("Weltanschauung", "worldview", "Das ist meine Weltanschauung.", "manual")
    assert result is True


def test_add_word_returns_false_on_duplicate(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Weltanschauung", "worldview", "", "manual")
    result = db.add_word("Weltanschauung", "worldview", "", "manual")
    assert result is False


def test_add_word_stores_correct_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Fingerspitzengefühl", "intuition", "Er hat Fingerspitzengefühl.", "correction")
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM vocabulary WHERE word = 'Fingerspitzengefühl'").fetchone()
    assert row["translation"] == "intuition"
    assert row["source"] == "correction"
    assert row["interval"] == 1.0
    assert row["ease"] == 2.5
    assert row["reviews"] == 0
    conn.close()


def test_get_due_words_returns_due_words(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Sehnsucht", "longing", "", "manual")
    result = db.get_due_words()
    assert len(result) == 1
    assert result[0]["word"] == "Sehnsucht"


def test_get_due_words_excludes_future_cards(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Sehnsucht", "longing", "", "manual")
    # Manually push due_date into the future
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    future = (date.today() + timedelta(days=5)).isoformat()
    conn.execute("UPDATE vocabulary SET due_date = ?", (future,))
    conn.commit()
    conn.close()
    result = db.get_due_words()
    assert len(result) == 0


def test_get_due_words_orders_by_due_date_then_id(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.add_word("Alpha", "a", "", "manual")
    db.add_word("Beta", "b", "", "manual")
    # Both due today — should come back in id order
    result = db.get_due_words()
    assert result[0]["word"] == "Alpha"
    assert result[1]["word"] == "Beta"
