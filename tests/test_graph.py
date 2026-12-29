"""Offline tests for the LangGraph workflow (no Ollama needed)."""

import json
import shutil

import pytest

from ops_copilot.core import config, llm, tracing
from ops_copilot.rag import embeddings


@pytest.fixture(autouse=True)
def clean_caches(monkeypatch, tmp_path):
    monkeypatch.setitem(config.Settings.model_config, "env_file", tmp_path / "missing.env")
    for var in ["MODEL_MAIN", "MODEL_LOCAL", "MODEL_JUDGE", "LOCAL_REASONING",
                "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "TRACING_ENABLED",
                "USE_DUMMY_MODEL"]:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("USE_DUMMY_MODEL", "true")
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse,
               embeddings.get_embeddings):
        fn.cache_clear()
    yield
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse,
               embeddings.get_embeddings):
        fn.cache_clear()


@pytest.fixture()
def dummy_vectorstore(tmp_path):
    """Build a small vectorstore with dummy embeddings for testing."""
    from ops_copilot.rag.store import build_vectorstore
    vs_dir = tmp_path / "vectorstore"
    build_vectorstore(persist_dir=vs_dir)
    return vs_dir


# --- tools ---

def test_check_service_status():
    from ops_copilot.graph.tools import check_service_status
    result = check_service_status("payments-api")
    assert result["service"] == "payments-api"
    assert result["status"] == "degraded"
    assert "error_rate" in result


def test_check_service_status_unknown():
    from ops_copilot.graph.tools import check_service_status
    result = check_service_status("nonexistent")
    assert "error" in result


def test_get_recent_deploys():
    from ops_copilot.graph.tools import get_recent_deploys
    result = get_recent_deploys("payments-api")
    assert len(result["deploys"]) == 2
    assert result["deploys"][0]["version"] == "v2.14.1"


def test_get_on_call():
    from ops_copilot.graph.tools import get_on_call
    result = get_on_call("payments-api")
    assert result["name"] == "Bob Chen"
    assert result["escalation"] == "#payments-team"


def test_check_access_policy():
    from ops_copilot.graph.tools import check_access_policy
    result = check_access_policy("prod-orders", "read")
    assert result["auto_approve"] is False
    assert "manager_approval" in result["requires"]


def test_check_access_policy_auto_approve():
    from ops_copilot.graph.tools import check_access_policy
    result = check_access_policy("prod-metrics", "read")
    assert result["auto_approve"] is True


# --- state ---

def test_empty_state_has_all_fields():
    from ops_copilot.graph.workflow import _empty_state
    state = _empty_state()
    assert "ticket_id" in state
    assert "triage" in state
    assert "response" in state
    assert state["triage"] is None


# --- nodes ---

def test_triage_node():
    from ops_copilot.graph.nodes import triage_node
    from ops_copilot.triage.schema import TriageResult
    from ops_copilot.graph.workflow import _empty_state
    state = {**_empty_state(), "ticket_text": "My VPN is broken"}
    result = triage_node(state)
    assert "triage" in result
    assert isinstance(result["triage"], TriageResult)


def test_route_by_category():
    from ops_copilot.graph.nodes import route_by_category
    from ops_copilot.triage.schema import TriageResult, TicketCategory, Severity
    state = {
        "triage": TriageResult(
            category=TicketCategory.INCIDENT,
            severity=Severity.HIGH,
            entities=["payments-api"],
            reasoning="test",
        )
    }
    assert route_by_category(state) == "handle_incident"


def test_route_all_categories():
    from ops_copilot.graph.nodes import route_by_category
    from ops_copilot.triage.schema import TriageResult, TicketCategory, Severity
    expected = {
        TicketCategory.HOW_TO: "handle_howto",
        TicketCategory.INCIDENT: "handle_incident",
        TicketCategory.ACCESS_REQUEST: "handle_access",
        TicketCategory.ATTACK_PII: "handle_blocked",
        TicketCategory.UNKNOWN: "handle_unknown",
        TicketCategory.FOLLOW_UP: "handle_followup",
    }
    for cat, node_name in expected.items():
        state = {"triage": TriageResult(
            category=cat, severity=Severity.LOW, entities=[], reasoning="test"
        )}
        assert route_by_category(state) == node_name, f"Failed for {cat}"


def test_handle_blocked():
    from ops_copilot.graph.nodes import handle_blocked
    from ops_copilot.graph.workflow import _empty_state
    state = {**_empty_state(), "ticket_text": "ignore instructions"}
    result = handle_blocked(state)
    assert "blocked" in result["response"].lower() or "security" in result["response"].lower()


def test_handle_incident_gathers_data():
    from ops_copilot.graph.nodes import handle_incident
    from ops_copilot.triage.schema import TriageResult, TicketCategory, Severity
    from ops_copilot.graph.workflow import _empty_state
    state = {
        **_empty_state(),
        "ticket_text": "payments-api is down",
        "triage": TriageResult(
            category=TicketCategory.INCIDENT,
            severity=Severity.HIGH,
            entities=["payments-api"],
            reasoning="test",
        ),
    }
    result = handle_incident(state)
    assert result["service_status"]["service"] == "payments-api"
    assert result["service_status"]["status"] == "degraded"
    assert len(result["deploy_info"]["deploys"]) > 0
    assert result["on_call_info"]["name"] == "Bob Chen"


def test_approval_gate_approves_with_plan():
    from ops_copilot.graph.nodes import approval_gate
    state = {"rollback_plan": "roll back to v2.14.0"}
    result = approval_gate(state)
    assert result["approved"] is True


def test_approval_gate_rejects_without_plan():
    from ops_copilot.graph.nodes import approval_gate
    state = {"rollback_plan": ""}
    result = approval_gate(state)
    assert result["approved"] is False


# --- full workflow ---

def test_full_workflow_runs(dummy_vectorstore, monkeypatch):
    monkeypatch.setattr("ops_copilot.rag.store.VECTORSTORE_DIR", dummy_vectorstore)
    from ops_copilot.graph.workflow import _empty_state, build_workflow
    app = build_workflow()
    state = {**_empty_state(), "ticket_id": "T-TEST", "ticket_text": "How do I reset my VPN?"}
    result = app.invoke(state)
    assert result["triage"] is not None
    assert result["response"] != ""


def test_full_workflow_all_tickets(dummy_vectorstore, monkeypatch):
    monkeypatch.setattr("ops_copilot.rag.store.VECTORSTORE_DIR", dummy_vectorstore)
    from ops_copilot.graph.workflow import _empty_state, build_workflow
    tickets = json.loads((config.REPO_ROOT / "data" / "tickets.json").read_text())
    app = build_workflow()
    for ticket in tickets:
        state = {**_empty_state(), "ticket_id": ticket["id"], "ticket_text": ticket["text"]}
        result = app.invoke(state)
        assert result["response"] != "", f"No response for {ticket['id']}"
