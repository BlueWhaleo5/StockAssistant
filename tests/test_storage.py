import sqlite3

from src.storage import db


def test_init_db_creates_tables(tmp_path, monkeypatch):
    target = tmp_path / "test.db"
    monkeypatch.setattr(db, "get_path", lambda key: target)
    db.init_db()
    names = {r[0] for r in sqlite3.connect(target).execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"runs", "predictions", "paper_trades"} <= names
