"""Offline tests for the observability module (Phase 5)."""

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


# --- @traced decorator ---

def test_traced_is_noop_when_tracing_off():
    """When Langfuse is not configured, @traced runs the original function."""
    from ops_copilot.core.observability import traced

    @traced("test_span")
    def add(a, b):
        return a + b

    assert add(2, 3) == 5


def test_traced_preserves_function_name():
    from ops_copilot.core.observability import traced

    @traced("my_span")
    def my_func():
        pass

    assert my_func.__name__ == "my_func"


def test_traced_preserves_return_value():
    from ops_copilot.core.observability import traced

    @traced("test_dict")
    def make_dict():
        return {"key": "value", "count": 42}

    result = make_dict()
    assert result == {"key": "value", "count": 42}


# --- score_trace ---

def test_score_trace_noop_when_tracing_off():
    """score_trace should silently do nothing when Langfuse is not configured."""
    from ops_copilot.core.observability import score_trace
    score_trace("test_score", 1.0)


def test_score_span_noop_when_tracing_off():
    from ops_copilot.core.observability import score_span
    score_span("test_score", "category_value")


# --- log_dataset_item ---

def test_log_dataset_item_noop_when_tracing_off():
    """log_dataset_item should silently do nothing when Langfuse is not configured."""
    from ops_copilot.core.observability import log_dataset_item
    log_dataset_item(
        input_data={"ticket_id": "T-TEST", "ticket_text": "test"},
        output_data={"category": "how_to", "response": "test response"},
    )


# --- ensure_dataset ---

def test_ensure_dataset_noop_when_tracing_off():
    from ops_copilot.core.observability import ensure_dataset
    ensure_dataset()


# --- full workflow with @traced decorators ---

def test_traced_nodes_work_in_full_workflow(tmp_path, monkeypatch):
    """Verify @traced decorators don't break the graph when tracing is off."""
    from ops_copilot.rag.store import build_vectorstore
    vs_dir = tmp_path / "vectorstore"
    build_vectorstore(persist_dir=vs_dir)
    monkeypatch.setattr("ops_copilot.rag.store.VECTORSTORE_DIR", vs_dir)

    from ops_copilot.graph.workflow import _empty_state, build_workflow
    app = build_workflow()
    state = {**_empty_state(), "ticket_id": "T-OBS", "ticket_text": "How do I reset my VPN?"}
    result = app.invoke(state)
    assert result["response"] != ""
    assert result["triage"] is not None
