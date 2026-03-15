import sqlite3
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
