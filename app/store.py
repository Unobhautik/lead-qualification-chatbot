"""Qualified leads (the hand off to the sales team): SQLite locally, Postgres when DATABASE_URL is set."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = ("journey", "name", "intent", "category", "budget", "postcode", "property_id", "match_ids", "phone", "email")


def _row(thread_id: str, seq: int, lead: dict) -> tuple:
    return (thread_id, seq, datetime.now(timezone.utc).isoformat(timespec="seconds"),
            lead.get("journey"), lead.get("name"), lead.get("intent"), lead.get("category"), lead.get("budget"),
            lead.get("postcode"), lead.get("property_id"), json.dumps(lead.get("match_ids") or []),
            lead.get("phone"), lead.get("email"))


def _out(rows: list[dict]) -> list[dict]:
    for r in rows:
        r["match_ids"] = json.loads(r["match_ids"] or "[]")
        r["created_at"] = str(r["created_at"])
    return rows


class LeadStore:
    """SQLite store (default, zero setup)."""

    def __init__(self, path: Path | str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL, seq INTEGER NOT NULL, created_at TEXT NOT NULL,
                journey TEXT, name TEXT, intent TEXT, category TEXT, budget INTEGER, postcode TEXT,
                property_id TEXT, match_ids TEXT, phone TEXT, email TEXT,
                UNIQUE(thread_id, seq))"""
        )
        self.conn.commit()

    def save(self, thread_id: str, seq: int, lead: dict) -> None:
        with self.lock:
            self.conn.execute(
                f"INSERT OR IGNORE INTO leads (thread_id, seq, created_at, {', '.join(COLUMNS)}) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", _row(thread_id, seq, lead))
            self.conn.commit()

    def all(self) -> list[dict]:
        with self.lock:
            cur = self.conn.execute("SELECT * FROM leads ORDER BY id DESC")
            cols = [c[0] for c in cur.description]
            return _out([dict(zip(cols, r)) for r in cur.fetchall()])


class PgLeadStore:
    """Postgres store, e.g. Neon free tier."""

    def __init__(self, pool):
        self.pool = pool
        with self.pool.connection() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS leads (
                    id BIGSERIAL PRIMARY KEY,
                    thread_id TEXT NOT NULL, seq INTEGER NOT NULL, created_at TIMESTAMPTZ NOT NULL,
                    journey TEXT, name TEXT, intent TEXT, category TEXT, budget BIGINT, postcode TEXT,
                    property_id TEXT, match_ids TEXT, phone TEXT, email TEXT,
                    UNIQUE(thread_id, seq))"""
            )

    def save(self, thread_id: str, seq: int, lead: dict) -> None:
        with self.pool.connection() as conn:
            conn.execute(
                f"INSERT INTO leads (thread_id, seq, created_at, {', '.join(COLUMNS)}) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (thread_id, seq) DO NOTHING",
                _row(thread_id, seq, lead))

    def all(self) -> list[dict]:
        from psycopg.rows import dict_row

        with self.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM leads ORDER BY id DESC LIMIT 500")
            return _out(list(cur.fetchall()))


def make_store():
    from app.config import get_settings

    s = get_settings()
    if s.database_url:
        from app.db import get_pool

        return PgLeadStore(get_pool())
    return LeadStore(s.storage_dir / "leads.sqlite")
