"""Local SQLite store. The event log is the ledger (see docs/decisions.md).

Budgets and rate limits are queries over what actually happened rather than
counters that have to be kept in step, so a crash or a half-finished session can
never leave the accounting wrong. Everything stays in one file on the user's
machine and can be exported to JSON Lines for humans and the eval harness.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Self

from poison.personas.storage import data_dir
from poison.urls import site_of_url

SCHEMA_VERSION = 1
DB_FILE = "poison.db"

# Columns promoted out of the event dict; everything else is kept as JSON.
_COLUMNS = ("event", "persona", "session", "url", "domain", "day", "ts", "ts_epoch")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id       INTEGER PRIMARY KEY,
    ts       TEXT    NOT NULL,          -- ISO-8601 UTC
    ts_epoch REAL    NOT NULL,          -- for window queries
    day      TEXT    NOT NULL,          -- local civil date, for daily budgets
    event    TEXT    NOT NULL,
    persona  TEXT,
    session  TEXT,
    url      TEXT,
    domain   TEXT,                      -- registrable domain of url
    detail   TEXT                       -- JSON for anything else
);
CREATE INDEX IF NOT EXISTS events_day_event ON events(day, event);
CREATE INDEX IF NOT EXISTS events_domain_ts ON events(domain, ts_epoch);
CREATE INDEX IF NOT EXISTS events_event_ts  ON events(event, ts_epoch);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def db_path() -> Path:
    return data_dir() / DB_FILE


def local_day(now: datetime | None = None) -> str:
    """The user's civil date. Daily budgets should mean what a human means."""
    return (now or datetime.now().astimezone()).astimezone().date().isoformat()


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=10000")
    _migrate(conn)
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise RuntimeError(
            f"{db_path()} was written by a newer Poison (schema v{version}); upgrade Poison."
        )
    with conn:
        conn.executescript(_SCHEMA)
        conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")


class Store:
    """Append-only event log plus a small key/value settings table."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    @classmethod
    def open(cls, path: Path | None = None) -> Store:
        return cls(connect(path))

    @classmethod
    def open_readonly(cls, path: Path | None = None) -> Store:
        """Snapshot reads without creating, migrating or writing the user's DB.

        Before the first session there may be no DB. A private empty store then
        provides the same schema, with query_only preventing accidental writes.
        SQLite may still create/update WAL/SHM coordination files for an existing
        WAL database; read-only here protects application data, not filesystem
        metadata or SQLite's shared-memory bookkeeping.
        """
        path = path if path is not None else data_dir(create=False) / DB_FILE
        if path.exists():
            conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", timeout=10.0, uri=True)
        else:
            conn = sqlite3.connect(":memory:")
            _migrate(conn)
        try:
            conn.row_factory = sqlite3.Row
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version != SCHEMA_VERSION:
                raise RuntimeError("read-only database schema is incompatible")
            conn.execute("PRAGMA query_only=ON")
            # Keep related counters/history in one database snapshot per reply.
            conn.execute("BEGIN")
            return cls(conn)
        except BaseException:
            conn.close()
            raise

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self.conn.close()

    # --- writing -------------------------------------------------------
    def record(self, event: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
        """Record one event. Unknown keys are preserved as JSON in `detail`."""
        if "event" not in event:
            raise ValueError("event dicts need an 'event' key")
        moment = (now or datetime.now(UTC)).astimezone(UTC)
        row = {k: event.get(k) for k in _COLUMNS}
        row["ts"] = row["ts"] or moment.isoformat(timespec="seconds")
        row["ts_epoch"] = row["ts_epoch"] or moment.timestamp()
        row["day"] = row["day"] or local_day(moment)
        if row["url"] and not row["domain"]:
            row["domain"] = site_of_url(row["url"])
        detail = {k: v for k, v in event.items() if k not in _COLUMNS}
        with self.conn:
            self.conn.execute(
                "INSERT INTO events (ts, ts_epoch, day, event, persona, session, url, domain,"
                " detail) VALUES (:ts, :ts_epoch, :day, :event, :persona, :session, :url,"
                " :domain, :detail)",
                {**row, "detail": json.dumps(detail, default=str) if detail else None},
            )
        return {**row, **detail}

    # --- accounting ----------------------------------------------------
    def count_today(
        self,
        event: str,
        day: str | None = None,
        persona: str | None = None,
        domain: str | None = None,
    ) -> int:
        sql = "SELECT COUNT(*) FROM events WHERE day = ? AND event = ?"
        params: list[Any] = [day or local_day(), event]
        if persona:
            sql += " AND persona = ?"
            params.append(persona)
        if domain:
            sql += " AND domain = ?"
            params.append(domain)
        return int(self.conn.execute(sql, params).fetchone()[0])

    def last_epoch(
        self, event: str, domain: str | None = None, persona: str | None = None
    ) -> float | None:
        sql = "SELECT MAX(ts_epoch) FROM events WHERE event = ?"
        params: list[Any] = [event]
        if domain:
            sql += " AND domain = ?"
            params.append(domain)
        if persona:
            sql += " AND persona = ?"
            params.append(persona)
        value = self.conn.execute(sql, params).fetchone()[0]
        return float(value) if value is not None else None

    def seconds_since(
        self,
        event: str,
        now: datetime | None = None,
        domain: str | None = None,
        persona: str | None = None,
    ) -> float | None:
        last = self.last_epoch(event, domain=domain, persona=persona)
        if last is None:
            return None
        return (now or datetime.now(UTC)).astimezone(UTC).timestamp() - last

    def sessions_today(self, day: str | None = None, persona: str | None = None) -> int:
        return self.count_today("session_start", day=day, persona=persona)

    # --- reading -------------------------------------------------------
    def recent(self, limit: int = 20, event: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM events"
        params: list[Any] = []
        if event:
            sql += " WHERE event = ?"
            params.append(event)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        return [_row_to_event(r) for r in self.conn.execute(sql, params)]

    def all_events(self) -> Iterable[dict[str, Any]]:
        for row in self.conn.execute("SELECT * FROM events ORDER BY id"):
            yield _row_to_event(row)

    def days_active(self) -> int:
        return int(self.conn.execute("SELECT COUNT(DISTINCT day) FROM events").fetchone()[0])

    # --- settings ------------------------------------------------------
    def get(self, key: str, default: str | None = None) -> str | None:
        row = self.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    # --- housekeeping --------------------------------------------------
    def prune(self, keep_days: int) -> int:
        """Drop events older than keep_days whole days. Returns rows removed."""
        cutoff = datetime.now(UTC).timestamp() - keep_days * 86400
        with self.conn:
            cur = self.conn.execute("DELETE FROM events WHERE ts_epoch < ?", (cutoff,))
        return cur.rowcount


def _row_to_event(row: sqlite3.Row) -> dict[str, Any]:
    # sqlite3.Row iterates values, not keys, so .keys() is required here.
    event = {k: row[k] for k in row.keys() if k not in ("detail", "id")}  # noqa: SIM118
    if row["detail"]:
        event.update(json.loads(row["detail"]))
    return {k: v for k, v in event.items() if v is not None}
