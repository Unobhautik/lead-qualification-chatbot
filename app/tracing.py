"""Optional Langfuse tracing. Only on when LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set
(Langfuse Cloud free tier or self hosted). Every turn also logs latency and tokens locally."""
from __future__ import annotations

import logging
import os

from app.config import Settings

log = logging.getLogger(__name__)
_handler = None
_tried = False


def langfuse_handler(settings: Settings):
    global _handler, _tried
    if _tried:
        return _handler
    _tried = True
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return None
    try:
        os.environ.setdefault("LANGFUSE_PUBLIC_KEY", settings.langfuse_public_key)
        os.environ.setdefault("LANGFUSE_SECRET_KEY", settings.langfuse_secret_key)
        if settings.langfuse_host:
            os.environ.setdefault("LANGFUSE_HOST", settings.langfuse_host)
        from langfuse.langchain import CallbackHandler

        _handler = CallbackHandler()
        log.info("Langfuse tracing on")
    except Exception as exc:  # tracing must never break the chat
        log.warning("Langfuse not available: %s", exc)
    return _handler
