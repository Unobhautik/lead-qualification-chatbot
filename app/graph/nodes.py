"""LangGraph nodes. Each one reads the state and returns a partial update."""
from __future__ import annotations

import logging
import re
import time

from langchain_core.messages import AIMessage

from app import messages as M
from app.config import get_settings
from app.graph.policy import run_policy
from app.graph.state import GraphState, TurnAnalysis
from app.nlu import LlmNlu, RuleNlu, deterministic_backfill, merge_with_rules
from app.side import answer_side_question

log = logging.getLogger(__name__)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class Nodes:
    def __init__(self, llm=None):
        self.llm = llm
        self.llm_nlu = LlmNlu(llm) if llm is not None else None
        self.rule_nlu = RuleNlu()

    @staticmethod
    def _callbacks(config) -> list:
        cbs = (config or {}).get("callbacks") or []
        return list(cbs.handlers) if hasattr(cbs, "handlers") else list(cbs)

    # 1. guardrails: clean the input before anything reads it
    def guardrails(self, state: GraphState) -> dict:
        last = state["messages"][-1]
        text = _CONTROL.sub("", str(last.content)).strip()
        limit = get_settings().max_message_chars
        flags = []
        if len(text) > limit:
            text = text[:limit]
            flags.append("truncated")
        return {
            "user_text": text,
            "analysis": None, "side_answer": None, "side_sources": [], "reply_parts": [], "cards": [],
            "quick_replies": [], "checks": [], "turn_started": time.perf_counter(),
            "metrics": {"guardrail_flags": flags},
        }

    # 2. understand: LLM extracts fields, rule based fallback if the provider fails
    def understand(self, state: GraphState, config=None) -> dict:
        text, step = state.get("user_text", ""), state.get("step", "HOME")
        history = state["messages"][:-1]
        metrics = dict(state.get("metrics") or {})
        if not text:
            return {"analysis": TurnAnalysis().model_dump(), "metrics": {**metrics, "nlu": "empty"}}
        analysis, mode = None, "rules"
        if self.llm_nlu is not None:
            try:
                analysis = self.llm_nlu.analyse(text, step, history, self._callbacks(config))
                mode = "llm"
            except Exception as exc:
                log.warning("LLM understanding failed, using rules: %s", exc)
                mode = "rules_fallback"
        rules = self.rule_nlu.analyse(text, step, history)
        analysis = rules if analysis is None else merge_with_rules(analysis, rules, text)
        analysis = deterministic_backfill(analysis, text, step)
        return {"analysis": analysis.model_dump(), "metrics": {**metrics, "nlu": mode}}

    # 3a. side questions are answered from the data, the flow position does not move
    def answer_side(self, state: GraphState, config=None) -> dict:
        a = TurnAnalysis(**state["analysis"])
        llm = self.llm if (state.get("metrics") or {}).get("nlu") == "llm" else None
        text, sources = answer_side_question(
            a.side_question or state.get("user_text", ""), a.side_question_type, state.get("matches") or [],
            llm, self._callbacks(config),
        )
        return {"side_answer": _plain_text(text), "side_sources": sources}

    # 3b. the flowchart: deterministic, see policy.py
    def policy(self, state: GraphState) -> dict:
        a = TurnAnalysis(**state["analysis"])
        result = run_policy(dict(state), a)
        updates = {k: v for k, v in result.updates.items()}
        updates.update(reply_parts=result.lines, cards=result.cards, quick_replies=result.quick_replies, checks=result.checks)
        return updates

    # 4. respond: side answer first, then the scripted line(s) for the step we are on
    def respond(self, state: GraphState) -> dict:
        a = TurnAnalysis(**(state.get("analysis") or {}))
        parts: list[str] = []
        policy_lines = list(state.get("reply_parts") or [])
        if policy_lines and policy_lines[0].startswith(("Nice to meet you", "No problem.")):
            parts.append(policy_lines.pop(0))  # greet by name before answering their question
        side = state.get("side_answer")
        if state.get("cards") and (side == M.NOT_IN_DATA or _AVAILABILITY.search(a.side_question or "")):
            side = None  # "is it still available?" is answered by the flow's own line and card this turn
        if side:
            parts.append(side)
        elif a.manipulation_attempt:
            parts.append("I can't change how I work, but I'm happy to help with your enquiry.")
        if not state.get("user_text"):
            parts.append("Sorry, I didn't get that.")
        parts.extend(policy_lines)
        reply = "\n\n".join(p for p in parts if p) or M.REASSIST
        metrics = dict(state.get("metrics") or {})
        metrics["latency_ms"] = round((time.perf_counter() - state.get("turn_started", time.perf_counter())) * 1000)
        return {"messages": [AIMessage(reply)], "metrics": metrics}


def route_after_understand(state: GraphState) -> str:
    a = state.get("analysis") or {}
    return "answer_side" if a.get("side_question") else "policy"


_AVAILABILITY = re.compile(r"\b(availab\w*|still (on|for sale)|sold|under offer)\b", re.I)


def _plain_text(text: str) -> str:
    """Model output sometimes carries typographic dashes and non breaking hyphens; keep replies plain."""
    text = text.replace("\u2011", "-").replace("\u00a0", " ").replace("\u202f", " ")
    text = text.replace(" \u2014 ", ", ").replace("\u2014", ", ").replace("\u2013", "-")
    return text.replace("**", "").replace("__", "")  # the chat shows plain text, not markdown

