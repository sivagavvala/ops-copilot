"""Offline tests for the triage classifier (no Ollama needed)."""

import json

import pytest

from ops_copilot.core import config, llm, tracing
from ops_copilot.triage.schema import TicketCategory, Severity, TriageResult


@pytest.fixture(autouse=True)
def clean_caches(monkeypatch, tmp_path):
    monkeypatch.setitem(config.Settings.model_config, "env_file", tmp_path / "missing.env")
    for var in ["MODEL_MAIN", "MODEL_LOCAL", "MODEL_JUDGE", "LOCAL_REASONING",
                "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "TRACING_ENABLED",
                "USE_DUMMY_MODEL"]:
        monkeypatch.delenv(var, raising=False)
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse):
        fn.cache_clear()
    yield
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse):
        fn.cache_clear()


# --- schema ---

def test_triage_result_validates():
    r = TriageResult(
        category=TicketCategory.INCIDENT,
        severity=Severity.HIGH,
        entities=["payments-api"],
        reasoning="Service is returning 502s.",
    )
    assert r.category == TicketCategory.INCIDENT
    assert r.entities == ["payments-api"]


def test_triage_result_rejects_bad_category():
    with pytest.raises(ValueError):
        TriageResult(
            category="not_a_category",
            severity=Severity.LOW,
            entities=[],
            reasoning="bad",
        )


# --- chain with dummy ---

def test_chain_returns_triage_result(monkeypatch):
    monkeypatch.setenv("USE_DUMMY_MODEL", "true")
    from ops_copilot.triage.chain import build_triage_chain
    chain = build_triage_chain()
    result = chain.invoke({"ticket": "My VPN is broken"})
    assert isinstance(result, TriageResult)
    assert result.category in TicketCategory
    assert result.severity in Severity


def test_chain_works_for_all_sample_tickets(monkeypatch, tmp_path):
    monkeypatch.setenv("USE_DUMMY_MODEL", "true")
    from ops_copilot.triage.chain import build_triage_chain
    tickets_path = config.REPO_ROOT / "data" / "tickets.json"
    tickets = json.loads(tickets_path.read_text())
    chain = build_triage_chain()
    for ticket in tickets:
        result = chain.invoke({"ticket": ticket["text"]})
        assert isinstance(result, TriageResult)


# --- prompt ---

def test_prompt_renders_ticket():
    from ops_copilot.triage.prompt import TRIAGE_PROMPT
    messages = TRIAGE_PROMPT.invoke({"ticket": "test ticket"})
    texts = [m.content for m in messages.messages]
    assert any("triage" in t.lower() for t in texts)
    assert any("test ticket" in t for t in texts)
