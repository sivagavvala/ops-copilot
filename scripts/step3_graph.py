"""Step 3: full LangGraph workflow — triage → branch → handler → response.

    uv run python scripts/step3_graph.py                # all tickets
    USE_DUMMY_MODEL=true uv run python scripts/step3_graph.py   # offline dummy

Runs every sample ticket through the compiled StateGraph.
Each ticket is triaged, routed to the correct handler (W1-W6),
and produces a final response.

What to look at in Langfuse (Tracing -> Traces):
  - one trace per ticket, named "step3-graph-<ticket_id>"
  - see the full chain of nodes that executed
  - compare responses across categories
"""

import json
from pathlib import Path

from langfuse import propagate_attributes

from ops_copilot.core.tracing import flush, get_callbacks
from ops_copilot.graph.workflow import _empty_state, build_workflow

TICKETS_PATH = Path(__file__).resolve().parent.parent / "data" / "tickets.json"


def run() -> None:
    app = build_workflow()
    tickets = json.loads(TICKETS_PATH.read_text())

    print(f"\n{'=' * 60}")
    print(f"LangGraph workflow  |  {len(tickets)} tickets")
    print(f"{'=' * 60}")

    for ticket in tickets:
        tid, text = ticket["id"], ticket["text"]
        with propagate_attributes(trace_name=f"step3-graph-{tid}", tags=["step3"]):
            state = {**_empty_state(), "ticket_id": tid, "ticket_text": text}
            result = app.invoke(state, config={"callbacks": get_callbacks()})

        triage = result.get("triage")
        category = triage.category if triage else "N/A"
        severity = triage.severity if triage else "N/A"
        response = result.get("response", "")

        print(f"\n{'─' * 60}")
        print(f"  Ticket:   {tid} ({ticket.get('workflow', '?')})")
        print(f"  Text:     {text[:80]}...")
        print(f"  Category: {category}")
        print(f"  Severity: {severity}")
        print(f"  Response: {response[:200]}")


if __name__ == "__main__":
    try:
        run()
    finally:
        flush()
