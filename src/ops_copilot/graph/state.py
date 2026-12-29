"""TicketState: the typed dict that flows through the full LangGraph workflow.

Every field exists because one node writes it and another reads it.
See the state table in CLAUDE.md for which nodes touch which fields.
"""

from typing import Any, TypedDict

from ops_copilot.triage.schema import TriageResult


class TicketState(TypedDict):
    # Input
    ticket_id: str
    ticket_text: str

    # Triage node writes, router + handlers read
    triage: TriageResult | None

    # handle_howto writes (RAG answer)
    rag_answer: str
    rag_sources: list[str]

    # handle_incident writes (tool results)
    service_status: dict[str, Any] | None
    deploy_info: dict[str, Any] | None
    on_call_info: dict[str, Any] | None
    rollback_plan: str

    # handle_incident → approval_gate writes
    approved: bool | None

    # handle_access writes (policy lookup)
    access_policy: dict[str, Any] | None

    # Final output — respond node reads
    response: str
