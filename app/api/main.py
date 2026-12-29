"""FastAPI back end for the web UI.

    POST /api/chat/start          new conversation, returns the greeting
    POST /api/chat                one visitor message, returns the bot's turn
    POST /api/chat/stream         same, as server-sent events (node progress, then the result)
    GET  /api/chat/{thread_id}    history and current slots (to restore a chat)
    GET  /api/leads               qualified leads captured so far
    GET  /api/health              model and data status
"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.bot import LeadBot
from app.config import get_settings
from app.data import get_dataset
from app.llm import get_llm, llm_enabled
from app.rag import get_faq_index
from app.db import make_checkpointer
from app.store import make_store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()
settings.storage_dir.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Ashcombe & Rowe lead qualification bot", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("WEB_ORIGINS", "http://localhost:3000").split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Postgres (Neon) when DATABASE_URL is set, otherwise SQLite files: same code either way
bot = LeadBot(llm=get_llm(), checkpointer=make_checkpointer(), store=make_store())
get_faq_index()  # build the FAQ index at startup, not on the first question

# simple per client rate limit: protects the free LLM quota from one noisy visitor
_RATE: dict[str, deque] = defaultdict(deque)
RATE_LIMIT, RATE_WINDOW_S, MAX_TURNS = 20, 60, 120


def _rate_limit(request: Request) -> None:
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _RATE[key]
    while q and now - q[0] > RATE_WINDOW_S:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        raise HTTPException(429, "Too many messages, please wait a moment.")
    q.append(now)


class ChatIn(BaseModel):
    thread_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    message: str = Field(min_length=1, max_length=2000)


def _check_turns(thread_id: str) -> None:
    if len(bot.state(thread_id).get("messages") or []) > MAX_TURNS * 2:
        raise HTTPException(409, "This conversation is very long. Please start a new chat.")


@app.post("/api/chat/start")
def start():
    return bot.start(uuid.uuid4().hex).as_dict()


@app.post("/api/chat")
def chat(body: ChatIn, request: Request):
    _rate_limit(request)
    _check_turns(body.thread_id)
    return bot.chat(body.thread_id, body.message).as_dict()


@app.post("/api/chat/stream")
def chat_stream(body: ChatIn, request: Request):
    _rate_limit(request)
    _check_turns(body.thread_id)

    def events():
        try:
            for ev in bot.chat_events(body.thread_id, body.message):
                yield {"event": ev["type"], "data": json.dumps(ev, default=str)}
        except Exception as exc:  # never leave the UI hanging
            logging.exception("chat failed")
            yield {"event": "error", "data": json.dumps({"message": str(exc)[:200]})}

    return EventSourceResponse(events())


@app.get("/api/chat/{thread_id}")
def get_chat(thread_id: str):
    if not bot.state(thread_id):
        raise HTTPException(404, "Unknown conversation")
    res = bot._result(thread_id, bot.last_reply(thread_id))
    return {"history": bot.history(thread_id), "slots": res.slots, "step": res.step, "ended": res.ended}


@app.get("/api/leads")
def leads(request: Request):
    # The sales team view shows contact details. Set LEADS_API_TOKEN to require
    # "Authorization: Bearer <token>"; left open by default so the demo runs with no setup.
    token = os.environ.get("LEADS_API_TOKEN")
    if token and request.headers.get("authorization") != f"Bearer {token}":
        raise HTTPException(401, "Unauthorised")
    return bot.store.all()


@app.get("/api/health")
def health():
    ds = get_dataset()
    return {
        "status": "ok",
        "llm": {"provider": settings.llm_provider, "model": settings.llm_model, "enabled": llm_enabled()},
        "embeddings": {"provider": settings.embedding_provider, "model": settings.embedding_model},
        "storage": {"database": "postgres" if settings.database_url else "sqlite", "vector_store": get_faq_index().backend},
        "data": {"listings": len(ds.listings), "seller_postcodes": len(ds.seller_postcodes), "faqs": len(ds.faqs)},
        "tracing": bool(settings.langfuse_public_key and settings.langfuse_secret_key),
    }
