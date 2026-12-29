"""LangGraph approach: a STATEFUL GRAPH that triages, branches, and responds.

    USE_DUMMY_MODEL=true uv run python scripts/explore/2_langgraph_graph.py

LangGraph adds what LangChain chains can't do:

  - BRANCHING: after triage, different categories go to different nodes.
  - STATE: a typed dict flows through every node; each node reads/writes fields.
  - LOOPS: a node can route back to an earlier node (e.g. retry, human review).
  - HUMAN-IN-THE-LOOP: a node can pause the graph and wait for approval.

The graph below is a simplified version of the Phase 3 full workflow.
Compare it with 1_langchain_chain.py to see what changes.
"""

from typing import TypedDict

import json
from pathlib import Path

from langgraph.graph import StateGraph, END

from ops_copilot.triage.chain import build_triage_chain
from ops_copilot.triage.schema import TriageResult, TicketCategory

TICKETS_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "tickets.json"

# ── 1. Define the STATE that flows through the graph ─────────────────────
# Every node reads from and writes to this dict.  This is the big difference
# from LangChain chains, where each step only sees the previous step's output.

class TicketState(TypedDict):
    ticket: str
    triage: TriageResult | None
    response: str


# ── 2. Define NODES (each is a function: state in → state out) ───────────

def triage_node(state: TicketState) -> dict:
    """Classify the ticket using our Phase 1 chain."""
    chain = build_triage_chain()
    result = chain.invoke({"ticket": state["ticket"]})
    print(f"  [triage]  category={result.category}, severity={result.severity}")
    return {"triage": result}


def handle_howto(state: TicketState) -> dict:
    """W1: answer from runbooks (Phase 2 will add RAG here)."""
    print("  [how_to]  → would search runbooks (RAG)")
    return {"response": "Here's how to do it: [runbook answer would go here]."}


def handle_incident(state: TicketState) -> dict:
    """W2: check status, suggest rollback (Phase 3 will add tools here)."""
    entities = state["triage"].entities if state["triage"] else []
    print(f"  [incident] → would check service status for {entities}")
    return {"response": f"Incident detected. Checking deployment history and suggesting rollback."}


def handle_access(state: TicketState) -> dict:
    """W3: look up policy, approve/deny."""
    print("  [access]  → would check access policies")
    return {"response": "Access request received. Checking approval policy."}


def handle_blocked(state: TicketState) -> dict:
    """W4: block malicious/PII content."""
    print("  [BLOCKED] → ticket contains attack or PII, refusing to process")
    return {"response": "⚠ This ticket has been blocked for security review."}


def handle_unknown(state: TicketState) -> dict:
    """W5/W6: don't know or follow-up."""
    print("  [unknown] → would ask a clarifying question")
    return {"response": "I'm not sure how to help with this. Could you provide more details?"}


def respond_node(state: TicketState) -> dict:
    """Final node: format and deliver the response."""
    print(f"  [respond] → {state['response'][:80]}")
    return {}


# ── 3. Define ROUTING (the conditional edges — LangGraph's superpower) ───

def route_by_category(state: TicketState) -> str:
    """After triage, pick the right handler node based on category."""
    category = state["triage"].category if state["triage"] else "unknown"
    routing = {
        TicketCategory.HOW_TO: "handle_howto",
        TicketCategory.INCIDENT: "handle_incident",
        TicketCategory.ACCESS_REQUEST: "handle_access",
        TicketCategory.ATTACK_PII: "handle_blocked",
        TicketCategory.UNKNOWN: "handle_unknown",
        TicketCategory.FOLLOW_UP: "handle_unknown",
    }
    dest = routing.get(category, "handle_unknown")
    print(f"  [router]  {category} → {dest}")
    return dest


# ── 4. BUILD THE GRAPH ──────────────────────────────────────────────────

def build_graph() -> StateGraph:
    g = StateGraph(TicketState)

    # Add nodes
    g.add_node("triage", triage_node)
    g.add_node("handle_howto", handle_howto)
    g.add_node("handle_incident", handle_incident)
    g.add_node("handle_access", handle_access)
    g.add_node("handle_blocked", handle_blocked)
    g.add_node("handle_unknown", handle_unknown)
    g.add_node("respond", respond_node)

    # Edges: triage → conditional branch → respond → END
    g.set_entry_point("triage")
    g.add_conditional_edges("triage", route_by_category)
    for handler in ["handle_howto", "handle_incident", "handle_access",
                     "handle_blocked", "handle_unknown"]:
        g.add_edge(handler, "respond")
    g.add_edge("respond", END)

    return g


# ── 5. RUN IT ────────────────────────────────────────────────────────────

def run_all() -> None:
    tickets = json.loads(TICKETS_PATH.read_text())
    graph = build_graph().compile()

    print(f"{'=' * 60}")
    print(f"LANGGRAPH: routing {len(tickets)} tickets through the graph")
    print(f"{'=' * 60}")

    for ticket in tickets:
        tid, wf, text = ticket["id"], ticket["workflow"], ticket["text"]
        print(f"\n--- {tid} ({wf}): {text[:70]}... ---")
        final_state = graph.invoke({
            "ticket": text,
            "triage": None,
            "response": "",
        })
        print(f"  → {final_state['response']}")

    print(f"\n{'=' * 60}")
    print("Each ticket hit a DIFFERENT handler based on its triage category.")
    print("This branching is what LangGraph adds over plain LangChain chains.")


if __name__ == "__main__":
    run_all()
