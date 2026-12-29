"""Step 5: traced workflow with per-node spans, scores, and dataset logging.

    uv run python scripts/step5_observe.py                # all tickets, real model
    uv run python scripts/step5_observe.py T-102           # single ticket
    USE_DUMMY_MODEL=true uv run python scripts/step5_observe.py   # offline dummy

Prerequisites:
  - Langfuse must be reachable (check with: uv run python scripts/check_env.py)
  - Vector store must be indexed (run once: uv run python scripts/step2_index.py)

What to look at in Langfuse (Traces):
  - Each ticket gets its own trace named "step5-<ticket_id>"
  - Expand a trace to see nested spans: triage → handler → respond
  - Click "Scores" tab on any trace to see:
      triage_category, triage_severity, entity_count,
      workflow_path, response_length, rag_source_count (W1 only)
  - Go to Datasets → "ops-copilot-tickets" to see logged pairs for future evals
"""

import json
import sys
from contextlib import nullcontext
from pathlib import Path

from ops_copilot.core.config import get_settings
from ops_copilot.core.observability import ensure_dataset
from ops_copilot.core.tracing import flush, get_callbacks, get_langfuse
from ops_copilot.graph.workflow import _empty_state, build_workflow

TICKETS_PATH = Path(__file__).resolve().parent.parent / "data" / "tickets.json"


def get_trace_url(trace_id: str) -> str:
    s = get_settings()
    return f"{s.langfuse_base_url}/trace/{trace_id}"


def run(ticket_filter: str | None = None) -> None:
    app = build_workflow()
    tickets = json.loads(TICKETS_PATH.read_text())

    if ticket_filter:
        tickets = [t for t in tickets if t["id"] == ticket_filter]
        if not tickets:
            print(f"No ticket found with id={ticket_filter}")
            return

    client = get_langfuse()
    tracing_active = client is not None

    if tracing_active:
        ensure_dataset()
        print(f"Langfuse: connected ({get_settings().langfuse_base_url})")
        print(f"Traces will appear under project traces.\n")
    else:
        print("Langfuse: not connected — running without tracing\n")

    print(f"{'=' * 60}")
    print(f"Traced workflow  |  {len(tickets)} ticket(s)")
    print(f"{'=' * 60}")

    for ticket in tickets:
        tid, text = ticket["id"], ticket["text"]
        workflow = ticket.get("workflow", "?")

        # start_as_current_observation creates a Langfuse trace that @observe
        # spans nest under and that score_current_trace can find.
        ctx = (
            client.start_as_current_observation(
                name=f"step5-{tid}",
                as_type="span",
                input={"ticket_id": tid, "ticket_text": text},
                metadata={"workflow": workflow},
            )
            if tracing_active and client
            else nullcontext()
        )

        trace_id = None
        with ctx:
            state = {**_empty_state(), "ticket_id": tid, "ticket_text": text}
            result = app.invoke(state, config={"callbacks": get_callbacks()})
            if tracing_active and client:
                trace_id = client.get_current_trace_id()

        triage = result.get("triage")
        category = triage.category if triage else "N/A"
        severity = triage.severity if triage else "N/A"
        response = result.get("response", "")

        print(f"\n{'─' * 60}")
        print(f"  Ticket:   {tid} ({workflow})")
        print(f"  Text:     {text[:80]}...")
        print(f"  Category: {category}")
        print(f"  Severity: {severity}")
        print(f"  Response: {response[:200]}")

        if trace_id:
            print(f"  Trace:    {get_trace_url(trace_id)}")

    print(f"\n{'=' * 60}")
    if tracing_active:
        print("Scores reported: triage_category, triage_severity, entity_count,")
        print("                 workflow_path, response_length")
        print("Dataset:         ops-copilot-tickets (check Datasets tab)")
    print("Done.")


if __name__ == "__main__":
    ticket_id = sys.argv[1] if len(sys.argv) > 1 else None
    try:
        run(ticket_id)
    finally:
        flush()
