import sqlite3
from datetime import datetime, timedelta

from modules.core import backup


def test_run_backup_if_due_creates_sqlite_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "get_data_dir", lambda: tmp_path)
    monkeypatch.setattr(backup, "BACKUP_INTERVAL_DAYS", 21)

    source = tmp_path / "database.db"
    with sqlite3.connect(source) as conn:
        conn.execute("create table sample (name text)")
        conn.execute("insert into sample values ('ok')")

    created = backup.run_backup_if_due(
        f"sqlite:///{source}",
        now=datetime(2026, 6, 12, 8, 0, 0),
    )

    assert created is not None
    with sqlite3.connect(created) as conn:
        assert conn.execute("select name from sample").fetchone()[0] == "ok"


def test_run_backup_if_due_skips_before_interval(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "get_data_dir", lambda: tmp_path)
    monkeypatch.setattr(backup, "BACKUP_INTERVAL_DAYS", 21)

    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    (backup_dir / "last_backup.txt").write_text(
        datetime(2026, 6, 1, 8, 0, 0).isoformat(timespec="seconds"),
        encoding="utf-8",
    )

    source = tmp_path / "database.db"
    with sqlite3.connect(source) as conn:
        conn.execute("create table sample (name text)")

    created = backup.run_backup_if_due(
        f"sqlite:///{source}",
        now=datetime(2026, 6, 12, 8, 0, 0),
    )

    assert created is None
    assert not list(backup_dir.glob("database_backup_*.db"))


def test_run_backup_if_due_runs_after_interval(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "get_data_dir", lambda: tmp_path)
    monkeypatch.setattr(backup, "BACKUP_INTERVAL_DAYS", 21)

    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    (backup_dir / "last_backup.txt").write_text(
        datetime(2026, 5, 1, 8, 0, 0).isoformat(timespec="seconds"),
        encoding="utf-8",
    )

    source = tmp_path / "database.db"
    with sqlite3.connect(source) as conn:
        conn.execute("create table sample (name text)")

    created = backup.run_backup_if_due(
        f"sqlite:///{source}",
        now=datetime(2026, 6, 12, 8, 0, 0),
    )

    assert created is not None
