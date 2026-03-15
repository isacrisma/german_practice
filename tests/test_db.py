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
