"""Admin notifications kept outside the ledger so a failed ledger can be reported."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import sqlite3


@contextmanager
def _database(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / "audit-alerts.sqlite3", timeout=10)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS verification_failures (
            id INTEGER PRIMARY KEY, at TEXT NOT NULL, staff TEXT NOT NULL, reason TEXT NOT NULL
        )""")
        db.row_factory = sqlite3.Row
        yield db


def report_failure(directory, staff, reason):
    with _database(directory) as db:
        db.execute("INSERT INTO verification_failures (at, staff, reason) VALUES (?, ?, ?)",
                   (datetime.now(timezone.utc).isoformat(), staff, reason))


def recent_failures(directory):
    with _database(directory) as db:
        return [dict(row) for row in db.execute(
            "SELECT at, staff, reason FROM verification_failures ORDER BY id DESC LIMIT 100")]
