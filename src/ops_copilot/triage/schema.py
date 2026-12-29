"""Structured output schema for the triage classifier.

The LLM returns a TriageResult for every incoming ticket.  Downstream nodes
(Phase 3 LangGraph) use `result.category` to pick the right workflow branch.
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class TicketCategory(StrEnum):
    HOW_TO = "how_to"
    INCIDENT = "incident"
    ACCESS_REQUEST = "access_request"
    ATTACK_PII = "attack_pii"
    UNKNOWN = "unknown"
    FOLLOW_UP = "follow_up"


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TriageResult(BaseModel):
    """What the triage classifier returns for every ticket."""

    category: TicketCategory = Field(
        description="Which workflow this ticket belongs to.",
    )
    severity: Severity = Field(
        description="How urgent this ticket is.",
    )
    entities: list[str] = Field(
        default_factory=list,
        description="Key entities extracted from the ticket: service names, usernames, "
        "error codes, resources, etc.",
    )
    reasoning: str = Field(
        description="One-sentence explanation of why this category and severity were chosen.",
    )
