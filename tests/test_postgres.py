"""Runs only when TEST_DATABASE_URL points at a Postgres with pgvector (CI starts one)."""
import os

import pytest

URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture
def pg(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    from app import config, db, rag

    config.get_settings.cache_clear()
    db.get_pool.cache_clear()
    rag.get_faq_index.cache_clear()
    yield
    config.get_settings.cache_clear()
    db.get_pool.cache_clear()
    rag.get_faq_index.cache_clear()


def test_conversation_and_lead_persist_in_postgres(pg):
    from app.bot import LeadBot
    from app.db import make_checkpointer
    from app.store import PgLeadStore, make_store

    store = make_store()
    assert isinstance(store, PgLeadStore)
    bot = LeadBot(llm=None, checkpointer=make_checkpointer(), store=store)
    tid = f"pg-{os.getpid()}"
    bot.start(tid)
    for msg in ["hi", "Tom", "sell", "gu5 7aq", "07911 123456", "tom@example.com"]:
        r = bot.chat(tid, msg)
    assert r.step == "E3"
    # a fresh bot on the same database resumes the same conversation
    bot2 = LeadBot(llm=None, checkpointer=make_checkpointer(), store=make_store())
    assert bot2.state(tid)["step"] == "E3"
    assert any(lead["thread_id"] == tid for lead in bot2.store.all())


def test_faq_search_with_pgvector(pg):
    from app.rag import get_faq_index

    ix = get_faq_index()
    assert ix.backend == "pgvector"
    hit = ix.search("Do you charge buyers a fee?", 1)[0]
    assert hit.faq_id == "FAQ-032" and hit.score > 0.8
