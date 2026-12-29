"""The chatbot as one object: used by the CLI, the API, the tests and the eval."""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field

from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import AIMessage, HumanMessage

from app import messages as M
from app.config import Settings, get_settings
from app.graph.build import build_graph
from app.graph.policy import initial_state
from app.parsing import mask_email, mask_phone
from app.store import LeadStore
from app.tracing import langfuse_handler

log = logging.getLogger(__name__)

PUBLIC_SLOTS = ("step", "lane", "journey", "outcome", "ended", "name", "intent", "wants_specific", "category",
                "budget", "budget_text", "postcode", "property_query", "selected_property", "candidates")


@dataclass
class TurnResult:
    thread_id: str
    reply: str
    step: str
    ended: bool
    quick_replies: list[str] = field(default_factory=list)
    cards: list[dict] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    slots: dict = field(default_factory=dict)
    analysis: dict | None = None
    side_sources: list[dict] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


class LeadBot:
    def __init__(self, llm=None, checkpointer=None, store: LeadStore | None = None, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.llm = llm
        self.graph = build_graph(llm, checkpointer)
        self.store = store or LeadStore()

    def _config(self, thread_id: str, callbacks: list) -> dict:
        return {"configurable": {"thread_id": thread_id}, "callbacks": callbacks,
                "metadata": {"langfuse_session_id": thread_id}, "run_name": "lead_bot_turn"}

    def start(self, thread_id: str | None = None) -> TurnResult:
        """Opens a conversation with the greeting ("How may I help you?")."""
        thread_id = thread_id or uuid.uuid4().hex
        cfg = {"configurable": {"thread_id": thread_id}}
        existing = self.graph.get_state(cfg).values
        if not existing:
            self.graph.update_state(cfg, {**initial_state(), "messages": [AIMessage(M.GREETING)]}, as_node="respond")
        return self._result(thread_id, M.GREETING if not existing else self.last_reply(thread_id))

    def chat(self, thread_id: str, text: str) -> TurnResult:
        cfg = {"configurable": {"thread_id": thread_id}}
        if not self.graph.get_state(cfg).values:
            self.start(thread_id)
        usage = UsageMetadataCallbackHandler()
        callbacks = [usage]
        lf = langfuse_handler(self.settings)
        if lf:
            callbacks.append(lf)
        before = len(self.graph.get_state(cfg).values.get("leads") or [])
        out = self.graph.invoke({"messages": [HumanMessage(text)]}, self._config(thread_id, callbacks))
        leads = out.get("leads") or []
        for seq in range(before, len(leads)):
            self.store.save(thread_id, seq, leads[seq])
        reply = out["messages"][-1].content
        res = self._result(thread_id, reply, out)
        tokens = {"input": 0, "output": 0, "total": 0}
        for model_usage in usage.usage_metadata.values():
            tokens["input"] += model_usage.get("input_tokens", 0)
            tokens["output"] += model_usage.get("output_tokens", 0)
            tokens["total"] += model_usage.get("total_tokens", 0)
        res.metrics = {**(out.get("metrics") or {}), "tokens": tokens, "models": list(usage.usage_metadata)}
        log.info("turn thread=%s step=%s nlu=%s latency_ms=%s tokens=%s", thread_id[:8], res.step,
                 res.metrics.get("nlu"), res.metrics.get("latency_ms"), tokens["total"])
        return res

    def chat_events(self, thread_id: str, text: str):
        """Same as chat(), but yields progress events while the graph runs (for the UI's live view)."""
        cfg = {"configurable": {"thread_id": thread_id}}
        if not self.graph.get_state(cfg).values:
            self.start(thread_id)
        usage = UsageMetadataCallbackHandler()
        callbacks = [usage]
        lf = langfuse_handler(self.settings)
        if lf:
            callbacks.append(lf)
        before = len(self.graph.get_state(cfg).values.get("leads") or [])
        for chunk in self.graph.stream({"messages": [HumanMessage(text)]}, self._config(thread_id, callbacks), stream_mode="updates"):
            for node in chunk:
                yield {"type": "node", "node": node}
        out = self.graph.get_state(cfg).values
        leads = out.get("leads") or []
        for seq in range(before, len(leads)):
            self.store.save(thread_id, seq, leads[seq])
        res = self._result(thread_id, out["messages"][-1].content, out)
        tokens = {"input": 0, "output": 0, "total": 0}
        for model_usage in usage.usage_metadata.values():
            for k, src in (("input", "input_tokens"), ("output", "output_tokens"), ("total", "total_tokens")):
                tokens[k] += model_usage.get(src, 0)
        res.metrics = {**(out.get("metrics") or {}), "tokens": tokens, "models": list(usage.usage_metadata)}
        yield {"type": "result", "result": res.as_dict()}

    def last_reply(self, thread_id: str) -> str:
        msgs = self.graph.get_state({"configurable": {"thread_id": thread_id}}).values.get("messages") or []
        return msgs[-1].content if msgs else M.GREETING

    def state(self, thread_id: str) -> dict:
        return self.graph.get_state({"configurable": {"thread_id": thread_id}}).values

    def history(self, thread_id: str) -> list[dict]:
        msgs = self.state(thread_id).get("messages") or []
        return [{"role": "user" if m.type == "human" else "bot", "text": m.content} for m in msgs]

    def _result(self, thread_id: str, reply: str, out: dict | None = None) -> TurnResult:
        st = out or self.state(thread_id)
        slots = {k: st.get(k) for k in PUBLIC_SLOTS}
        slots["phone"] = mask_phone(st.get("phone"))
        slots["email"] = mask_email(st.get("email"))
        quick = st.get("quick_replies") if out else ["Buy a home", "Sell a home"]
        return TurnResult(
            thread_id=thread_id, reply=reply, step=st.get("step", "HOME"), ended=bool(st.get("ended")),
            quick_replies=quick or [], cards=(st.get("cards") or []) if out else [], checks=(st.get("checks") or []) if out else [],
            slots=slots, analysis=st.get("analysis") if out else None,
            side_sources=(st.get("side_sources") or []) if out else [],
        )
