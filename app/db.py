"""Postgres connection pool, used only when DATABASE_URL is set (e.g. a free Neon database)."""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings


@lru_cache
def get_pool():
    from psycopg_pool import ConnectionPool

    url = get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    # prepare_threshold=None keeps it compatible with Neon's pooled (pgbouncer) endpoint
    return ConnectionPool(
        url, min_size=0, max_size=5, open=True, timeout=15,
        kwargs={"autocommit": True, "prepare_threshold": None},
    )


def make_checkpointer():
    """LangGraph checkpointer: Postgres when DATABASE_URL is set, otherwise SQLite on disk."""
    s = get_settings()
    if s.database_url:
        from langgraph.checkpoint.postgres import PostgresSaver

        saver = PostgresSaver(get_pool())
        saver.setup()  # creates the checkpoint tables on first run
        return saver
    import sqlite3

    from langgraph.checkpoint.sqlite import SqliteSaver

    s.storage_dir.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(s.storage_dir / "checkpoints.sqlite"), check_same_thread=False))
