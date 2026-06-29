from __future__ import annotations

import logging
import os
import re
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import unquote, urlparse

from config import get_data_dir


BACKUP_INTERVAL_DAYS = int(os.environ.get("PHOTORESIST_BACKUP_INTERVAL_DAYS", "21"))
CHECK_INTERVAL_SECONDS = int(os.environ.get("PHOTORESIST_BACKUP_CHECK_SECONDS", "86400"))
MAX_BACKUPS = int(os.environ.get("PHOTORESIST_MAX_BACKUPS", "24"))

logger = logging.getLogger(__name__)


def start_periodic_backup(database_uri: str) -> None:
    worker = threading.Thread(
        target=_backup_loop,
        args=(database_uri,),
        name="periodic-database-backup",
        daemon=True,
    )
    worker.start()


def run_backup_if_due(database_uri: str, now: datetime | None = None) -> Path | None:
    now = now or datetime.now()
    backup_dir = get_data_dir() / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    marker_path = backup_dir / "last_backup.txt"
    last_backup_at = _read_last_backup_at(marker_path)
    if last_backup_at and now - last_backup_at < timedelta(days=BACKUP_INTERVAL_DAYS):
        return None

    source_path = _sqlite_path_from_uri(database_uri)
    if not source_path.exists():
        logger.warning("Database backup skipped; database file does not exist: %s", source_path)
        return None

    target_path = backup_dir / f"database_backup_{now.strftime('%Y%m%d_%H%M%S')}.db"
    _sqlite_backup(source_path, target_path)
    marker_path.write_text(now.isoformat(timespec="seconds"), encoding="utf-8")
    _prune_old_backups(backup_dir)
    logger.info("Database backup created: %s", target_path)
    return target_path


def _backup_loop(database_uri: str) -> None:
    while True:
        try:
            run_backup_if_due(database_uri)
        except Exception:
            logger.exception("Periodic database backup failed")
        time.sleep(CHECK_INTERVAL_SECONDS)


def _sqlite_path_from_uri(database_uri: str) -> Path:
    if not database_uri.startswith("sqlite:///"):
        raise ValueError("Automatic backup only supports sqlite database URIs")
    parsed = urlparse(database_uri)
    if parsed.netloc:
        return Path(f"//{parsed.netloc}{unquote(parsed.path)}")
    path = unquote(parsed.path)
    match = re.match(r"^/([A-Za-z]:[\\/].*)$", path)
    if os.name == "nt" and match:
        path = match.group(1)
    return Path(path)


def _sqlite_backup(source_path: Path, target_path: Path) -> None:
    with sqlite3.connect(source_path) as source, sqlite3.connect(target_path) as target:
        source.backup(target)


def _read_last_backup_at(marker_path: Path) -> datetime | None:
    if not marker_path.exists():
        return None
    try:
        return datetime.fromisoformat(marker_path.read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def _prune_old_backups(backup_dir: Path) -> None:
    backups = sorted(
        backup_dir.glob("database_backup_*.db"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for old_backup in backups[MAX_BACKUPS:]:
        old_backup.unlink(missing_ok=True)
