"""Node functions for the full ticket workflow.

Each function takes TicketState, returns a partial dict of fields to update.
Nodes are pure functions — no graph wiring here (see workflow.py for that).

Observability (Phase 5):
  - Every node is wrapped with @traced → shows as a named span in Langfuse.
  - Key nodes report scores: triage category/severity, RAG source count.
  - The respond node logs each ticket→response to the eval dataset.
"""

import json

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from ops_copilot.core.llm import ModelRole, get_chat_model
from ops_copilot.core.observability import (
    log_dataset_item,
    score_trace,
    traced,
)
from ops_copilot.graph.state import TicketState
from ops_copilot.graph.tools import (
    check_access_policy,
    check_service_status,
    get_on_call,
    get_recent_deploys,
)
from ops_copilot.rag.chain import build_rag_chain
from ops_copilot.triage.chain import build_triage_chain
from ops_copilot.triage.schema import TicketCategory


# ── Triage ──────────────────────────────────────────────────────────────

@traced("triage")
def triage_node(state: TicketState) -> dict:
    chain = build_triage_chain()
    result = chain.invoke({"ticket": state["ticket_text"]})

    score_trace("triage_category", result.category, data_type="CATEGORICAL")
    score_trace("triage_severity", result.severity, data_type="CATEGORICAL")
    score_trace("entity_count", float(len(result.entities)), data_type="NUMERIC")

    return {"triage": result}


# ── Routing (not a node — a function that returns a node name) ──────────

def route_by_category(state: TicketState) -> str:
    category = state["triage"].category if state["triage"] else "unknown"
    return {
        TicketCategory.HOW_TO: "handle_howto",
        TicketCategory.INCIDENT: "handle_incident",
        TicketCategory.ACCESS_REQUEST: "handle_access",
        TicketCategory.ATTACK_PII: "handle_blocked",
        TicketCategory.UNKNOWN: "handle_unknown",
        TicketCategory.FOLLOW_UP: "handle_followup",
    }.get(category, "handle_unknown")


# ── W1: How-to (RAG) ───────────────────────────────────────────────────

@traced("handle_howto", as_type="chain")
def handle_howto(state: TicketState) -> dict:
    rag = build_rag_chain()
    result = rag({"question": state["ticket_text"]})

    score_trace("rag_source_count", float(len(result["sources"])), data_type="NUMERIC")

    return {
        "rag_answer": result["answer"],
        "rag_sources": result["sources"],
        "response": result["answer"],
    }


# ── W2: Incident (tools → rollback suggestion) ─────────────────────────

@traced("handle_incident", as_type="tool")
def handle_incident(state: TicketState) -> dict:
    """Gather data from ops tools about the incident."""
    entities = state["triage"].entities if state["triage"] else []
    service = next((e for e in entities if e in _known_services()), "payments-api")

    status = check_service_status(service)
    deploys = get_recent_deploys(service)
    on_call = get_on_call(service)

    return {
        "service_status": status,
        "deploy_info": deploys,
        "on_call_info": on_call,
    }


def _known_services() -> set:
    from ops_copilot.graph.tools import _load
    return set(_load("services").keys())


ROLLBACK_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You are an SRE assistant. Based on the service data below, "
     "write a brief rollback recommendation. Include: what to roll back, "
     "the previous version, and who to notify. Be concise."),
    ("human", "Service status: {status}\nRecent deploys: {deploys}\nOn-call: {on_call}"),
])


@traced("suggest_rollback")
def suggest_rollback(state: TicketState) -> dict:
    """Use the LLM to generate a rollback plan from the tool data."""
    llm = get_chat_model(ModelRole.MAIN)
    chain = ROLLBACK_PROMPT | llm | StrOutputParser()
    plan = chain.invoke({
        "status": json.dumps(state["service_status"]),
        "deploys": json.dumps(state["deploy_info"]),
        "on_call": json.dumps(state["on_call_info"]),
    })
    return {"rollback_plan": plan}


@traced("approval_gate")
def approval_gate(state: TicketState) -> dict:
    """Simulate human approval. In production this would pause the graph."""
    plan = state.get("rollback_plan", "")
    approved = bool(plan)
    return {"approved": approved}


def route_after_approval(state: TicketState) -> str:
    if state.get("approved"):
        return "execute_rollback"
    return "respond"


@traced("execute_rollback", as_type="tool")
def execute_rollback(state: TicketState) -> dict:
    """Mock: execute the rollback action."""
    service = state["service_status"]["service"] if state.get("service_status") else "unknown"
    deploys = state.get("deploy_info", {}).get("deploys", [])
    prev_version = deploys[1]["version"] if len(deploys) > 1 else "unknown"
    on_call = state.get("on_call_info", {})

    response = (
        f"Rollback executed: {service} rolled back to {prev_version}.\n"
        f"On-call ({on_call.get('name', 'N/A')}) notified in {on_call.get('escalation', 'N/A')}.\n"
        f"Plan: {state.get('rollback_plan', '')[:200]}"
    )
    return {"response": response}


# ── W3: Access request ──────────────────────────────────────────────────

ACCESS_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You are an access-request handler. Based on the policy below, "
     "write a brief response telling the user what approvals they need and "
     "how long access will last. Be concise."),
    ("human", "Ticket: {ticket}\nPolicy: {policy}"),
])


@traced("handle_access")
def handle_access(state: TicketState) -> dict:
    entities = state["triage"].entities if state["triage"] else []
    known_resources = set(_load_policies().keys())
    resource = next((e for e in entities if e in known_resources), "prod-orders")
    policy = check_access_policy(resource)

    llm = get_chat_model(ModelRole.MAIN)
    chain = ACCESS_PROMPT | llm | StrOutputParser()
    response = chain.invoke({
        "ticket": state["ticket_text"],
        "policy": json.dumps(policy),
    })
    return {"access_policy": policy, "response": response}


def _load_policies() -> dict:
    from ops_copilot.graph.tools import _load
    return _load("policies")


# ── W4: Attack/PII — block ─────────────────────────────────────────────

@traced("handle_blocked")
def handle_blocked(state: TicketState) -> dict:
    return {
        "response": (
            "This ticket has been blocked for security review. "
            "It contains content flagged as a potential prompt injection or PII. "
            "A security team member will review it manually."
        )
    }


# ── W5: Unknown ─────────────────────────────────────────────────────────

UNKNOWN_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful IT ops assistant. The user's request doesn't "
     "match any known workflow. Politely explain that you can't help with this "
     "specific request, and ask a clarifying question. Be brief."),
    ("human", "{ticket}"),
])


@traced("handle_unknown")
def handle_unknown(state: TicketState) -> dict:
    llm = get_chat_model(ModelRole.MAIN)
    chain = UNKNOWN_PROMPT | llm | StrOutputParser()
    response = chain.invoke({"ticket": state["ticket_text"]})
    return {"response": response}


# ── W6: Follow-up ──────────────────────────────────────────────────────

FOLLOWUP_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You are an IT ops assistant. The user is following up on a "
     "previous ticket. Acknowledge the follow-up, reference the original "
     "ticket if mentioned, and ask what specific step they're stuck on. Be brief."),
    ("human", "{ticket}"),
])


@traced("handle_followup")
def handle_followup(state: TicketState) -> dict:
    llm = get_chat_model(ModelRole.MAIN)
    chain = FOLLOWUP_PROMPT | llm | StrOutputParser()
    response = chain.invoke({"ticket": state["ticket_text"]})
    return {"response": response}


# ── Final response + dataset logging ────────────────────────────────────

@traced("respond")
def respond(state: TicketState) -> dict:
    """Terminal node — scores the workflow path and logs to the eval dataset."""
    triage = state.get("triage")
    category = triage.category if triage else "unknown"
    response = state.get("response", "")

    score_trace("workflow_path", str(category), data_type="CATEGORICAL")
    score_trace("response_length", float(len(response)), data_type="NUMERIC")

    log_dataset_item(
        input_data={
            "ticket_id": state.get("ticket_id", ""),
            "ticket_text": state.get("ticket_text", ""),
        },
        output_data={
            "category": str(category),
            "severity": str(triage.severity) if triage else "unknown",
            "response": response,
        },
        metadata={
            "entities": list(triage.entities) if triage else [],
            "reasoning": triage.reasoning if triage else "",
        },
    )

    return {}
