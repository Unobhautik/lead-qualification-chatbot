"""Qualified leads, persisted in SQLite (the hand off to the sales team)."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


class LeadStore:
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
                """INSERT OR IGNORE INTO leads (thread_id, seq, created_at, journey, name, intent, category, budget,
                   postcode, property_id, match_ids, phone, email) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (thread_id, seq, datetime.now(timezone.utc).isoformat(timespec="seconds"), lead.get("journey"),
                 lead.get("name"), lead.get("intent"), lead.get("category"), lead.get("budget"), lead.get("postcode"),
                 lead.get("property_id"), json.dumps(lead.get("match_ids") or []), lead.get("phone"), lead.get("email")),
            )
            self.conn.commit()

    def all(self) -> list[dict]:
        with self.lock:
            cur = self.conn.execute("SELECT * FROM leads ORDER BY id DESC")
            cols = [c[0] for c in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        for r in rows:
            r["match_ids"] = json.loads(r["match_ids"] or "[]")
        return rows
