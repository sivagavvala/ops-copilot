"""Step 1: triage classifier — structured output from every sample ticket.

    uv run python scripts/step1_triage.py                # all tickets, main role
    uv run python scripts/step1_triage.py local           # use the local model
    USE_DUMMY_MODEL=true uv run python scripts/step1_triage.py   # offline dummy

What to look at in Langfuse (Tracing -> Traces):
  - one trace per ticket, named "step1-triage-<ticket_id>"
  - the structured output: category, severity, entities, reasoning
  - compare how main vs local classify the same tickets
"""

import json
import sys
from pathlib import Path

from langfuse import propagate_attributes

from ops_copilot.core.llm import ModelRole
from ops_copilot.core.tracing import flush, get_callbacks
from ops_copilot.triage.chain import build_triage_chain
from ops_copilot.triage.schema import TriageResult

TICKETS_PATH = Path(__file__).resolve().parent.parent / "data" / "tickets.json"


def run(role: ModelRole) -> None:
    chain = build_triage_chain(role)
    tickets = json.loads(TICKETS_PATH.read_text())

    print(f"\n{'=' * 60}")
    print(f"Triage classifier  |  role={role}  |  {len(tickets)} tickets")
    print(f"{'=' * 60}")

    for ticket in tickets:
        tid, text = ticket["id"], ticket["text"]
        with propagate_attributes(trace_name=f"step1-triage-{tid}", tags=["step1", role]):
            result: TriageResult = chain.invoke(
                {"ticket": text},
                config={"callbacks": get_callbacks()},
            )
        print(f"\n--- {tid} ({ticket['workflow']}) ---")
        print(f"  text:      {text[:80]}...")
        print(f"  category:  {result.category}")
        print(f"  severity:  {result.severity}")
        print(f"  entities:  {result.entities}")
        print(f"  reasoning: {result.reasoning}")


if __name__ == "__main__":
    role = ModelRole(sys.argv[1]) if len(sys.argv) > 1 else ModelRole.MAIN
    try:
        run(role)
    finally:
        flush()
