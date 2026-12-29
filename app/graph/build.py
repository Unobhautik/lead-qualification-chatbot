"""Wires the nodes into a LangGraph StateGraph.

    START -> guardrails -> understand -> (answer_side) -> policy -> respond -> END

One visitor message = one run of the graph. The checkpointer saves the state
under the conversation's thread_id, so the next message resumes at the same step.
"""
from __future__ import annotations

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.graph.nodes import Nodes, route_after_understand
from app.graph.state import GraphState


def build_graph(llm=None, checkpointer=None):
    n = Nodes(llm)
    g = StateGraph(GraphState)
    g.add_node("guardrails", n.guardrails)
    g.add_node("understand", n.understand)
    g.add_node("answer_side", n.answer_side)
    g.add_node("policy", n.policy)
    g.add_node("respond", n.respond)
    g.add_edge(START, "guardrails")
    g.add_edge("guardrails", "understand")
    g.add_conditional_edges("understand", route_after_understand, {"answer_side": "answer_side", "policy": "policy"})
    g.add_edge("answer_side", "policy")
    g.add_edge("policy", "respond")
    g.add_edge("respond", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())
