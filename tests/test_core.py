"""Offline tests for the core wiring (no Ollama, no Langfuse needed)."""

import pytest

from ops_copilot.core import config, llm, tracing


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch, tmp_path):
    """Isolate every test from the developer's real .env and caches."""
    monkeypatch.setitem(config.Settings.model_config, "env_file", tmp_path / "missing.env")
    for var in ["MODEL_MAIN", "MODEL_LOCAL", "MODEL_JUDGE", "LOCAL_REASONING",
                "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "TRACING_ENABLED"]:
        monkeypatch.delenv(var, raising=False)
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse):
        fn.cache_clear()
    yield
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse):
        fn.cache_clear()


def test_roles_map_to_configured_models(monkeypatch):
    monkeypatch.setenv("MODEL_MAIN", "m-main")
    monkeypatch.setenv("MODEL_LOCAL", "m-local")
    monkeypatch.setenv("MODEL_JUDGE", "m-judge")
    assert llm.get_chat_model(llm.ModelRole.MAIN).model == "m-main"
    assert llm.get_chat_model(llm.ModelRole.LOCAL).model == "m-local"
    assert llm.get_chat_model(llm.ModelRole.JUDGE).model == "m-judge"


def test_reasoning_switch_only_applies_to_local():
    assert llm.get_chat_model(llm.ModelRole.LOCAL).reasoning is False
    assert llm.get_chat_model(llm.ModelRole.MAIN).reasoning is None


def test_same_role_returns_cached_instance():
    assert llm.get_chat_model(llm.ModelRole.MAIN) is llm.get_chat_model(llm.ModelRole.MAIN)


def test_no_callbacks_without_keys():
    assert tracing.get_callbacks() == []


def test_no_callbacks_when_tracing_disabled(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-x")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-x")
    monkeypatch.setenv("TRACING_ENABLED", "false")
    assert tracing.get_callbacks() == []


def test_env_example_parses(monkeypatch):
    """.env.example must load cleanly (inline comments, booleans)."""
    monkeypatch.setitem(config.Settings.model_config, "env_file", config.REPO_ROOT / ".env.example")
    s = config.Settings()
    assert s.model_main == "gpt-oss:20b-cloud"
    assert s.local_reasoning is False
    assert s.tracing_enabled is True
