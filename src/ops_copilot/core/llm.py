"""Single factory for chat models.

Every node, agent and eval asks for a *role*, never a model name, so swapping
models (or providers later) is a one-line change in `.env`.

Roles:
  main  - the agent model (gpt-oss:20b-cloud by default)
  local - small on-device model for comparison runs (qwen3:4b)
  judge - stronger model used only for LLM-as-judge evals
"""

from enum import StrEnum
from functools import lru_cache

from langchain_ollama import ChatOllama

from ops_copilot.core.config import get_settings


class ModelRole(StrEnum):
    MAIN = "main"
    LOCAL = "local"
    JUDGE = "judge"


@lru_cache
def get_chat_model(role: ModelRole = ModelRole.MAIN, temperature: float = 0.0) -> ChatOllama:
    s = get_settings()
    model = {
        ModelRole.MAIN: s.model_main,
        ModelRole.LOCAL: s.model_local,
        ModelRole.JUDGE: s.model_judge,
    }[role]

    kwargs: dict = {
        "model": model,
        "base_url": s.ollama_base_url,
        "temperature": temperature,
    }
    # Only the local qwen3 gets the reasoning switch; cloud models keep their default.
    if role is ModelRole.LOCAL and s.local_reasoning is not None:
        kwargs["reasoning"] = s.local_reasoning
    return ChatOllama(**kwargs)
