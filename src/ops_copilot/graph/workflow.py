"""Full ticket workflow as a LangGraph StateGraph.

    from ops_copilot.graph.workflow import build_workflow
    app = build_workflow()
    result = app.invoke({"ticket_id": "T-102", "ticket_text": "...", ...})
"""

from langgraph.graph import StateGraph, END

from ops_copilot.graph.nodes import (
    approval_gate,
    execute_rollback,
    handle_access,
    handle_blocked,
    handle_followup,
    handle_howto,
    handle_incident,
    handle_unknown,
    respond,
    route_after_approval,
    route_by_category,
    suggest_rollback,
    triage_node,
)
from ops_copilot.graph.state import TicketState


def _empty_state() -> dict:
    """Default values for every TicketState field (used by callers)."""
    return {
        "ticket_id": "",
        "ticket_text": "",
        "triage": None,
        "rag_answer": "",
        "rag_sources": [],
        "service_status": None,
        "deploy_info": None,
        "on_call_info": None,
        "rollback_plan": "",
        "approved": None,
        "access_policy": None,
        "response": "",
    }


def build_workflow():
    """Build and compile the full ticket workflow graph."""
    g = StateGraph(TicketState)

    # ── Nodes ───────────────────────────────────────────────────────
    g.add_node("triage", triage_node)

    # W1: how-to (RAG)
    g.add_node("handle_howto", handle_howto)

    # W2: incident (4-node subflow)
    g.add_node("handle_incident", handle_incident)
    g.add_node("suggest_rollback", suggest_rollback)
    g.add_node("approval_gate", approval_gate)
    g.add_node("execute_rollback", execute_rollback)

    # W3: access request
    g.add_node("handle_access", handle_access)

    # W4: blocked
    g.add_node("handle_blocked", handle_blocked)

    # W5: unknown
    g.add_node("handle_unknown", handle_unknown)

    # W6: follow-up
    g.add_node("handle_followup", handle_followup)

    # Terminal
    g.add_node("respond", respond)

    # ── Edges ───────────────────────────────────────────────────────

    # Entry → triage → conditional routing
    g.set_entry_point("triage")
    g.add_conditional_edges("triage", route_by_category)

    # W1: howto → respond
    g.add_edge("handle_howto", "respond")

    # W2: incident → suggest_rollback → approval → conditional → respond
    g.add_edge("handle_incident", "suggest_rollback")
    g.add_edge("suggest_rollback", "approval_gate")
    g.add_conditional_edges("approval_gate", route_after_approval)
    g.add_edge("execute_rollback", "respond")

    # W3-W6: straight to respond
    g.add_edge("handle_access", "respond")
    g.add_edge("handle_blocked", "respond")
    g.add_edge("handle_unknown", "respond")
    g.add_edge("handle_followup", "respond")

    # Terminal
    g.add_edge("respond", END)

    return g.compile()
