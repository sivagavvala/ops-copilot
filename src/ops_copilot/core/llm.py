"""Single factory for chat models.

Every node, agent and eval asks for a *role*, never a model name, so swapping
models (or providers later) is a one-line change in `.env`.

Roles:
  main  - the agent model (gpt-oss:20b-cloud by default)
  local - small on-device model for comparison runs (qwen3:4b)
  judge - stronger model used only for LLM-as-judge evals

Set USE_DUMMY_MODEL=true in .env to skip Ollama entirely (returns canned responses).
"""

from enum import StrEnum
from functools import lru_cache
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_ollama import ChatOllama
from pydantic import BaseModel

from ops_copilot.core.config import get_settings


class ModelRole(StrEnum):
    MAIN = "main"
    LOCAL = "local"
    JUDGE = "judge"


def _schema_defaults(schema: type[BaseModel]) -> dict[str, Any]:
    """Build a dict of placeholder values from a Pydantic model's field types."""
    defaults: dict[str, Any] = {}
    for name, field_info in schema.model_fields.items():
        ann = field_info.annotation
        origin = getattr(ann, "__origin__", None)
        if origin is list:
            defaults[name] = []
        elif isinstance(ann, type) and issubclass(ann, StrEnum):
            defaults[name] = next(iter(ann))
        elif ann is str:
            defaults[name] = f"[dummy] {name}"
        elif ann is bool:
            defaults[name] = False
        elif ann is int:
            defaults[name] = 0
        else:
            defaults[name] = field_info.default
    return defaults


class DummyChatModel(BaseChatModel):
    """Drop-in replacement that returns a canned response without hitting Ollama."""

    model: str = "dummy"
    role: str = "main"

    @property
    def _llm_type(self) -> str:
        return "dummy"

    def _generate(self, messages: list[BaseMessage], stop: list[str] | None = None, **kwargs: Any) -> ChatResult:
        text = f"[dummy:{self.role}] Placeholder response (model={self.model})."
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])

    def with_structured_output(self, schema: type[BaseModel], *, include_raw: bool = False, **kwargs: Any) -> Runnable:
        """Return a Runnable that produces a default instance of the schema."""
        defaults = _schema_defaults(schema)

        def _parse(ai_message: AIMessage) -> BaseModel:
            return schema(**defaults)

        return self | RunnableLambda(_parse)


@lru_cache
def get_chat_model(role: ModelRole = ModelRole.MAIN, temperature: float = 0.0) -> BaseChatModel:
    s = get_settings()
    model = {
        ModelRole.MAIN: s.model_main,
        ModelRole.LOCAL: s.model_local,
        ModelRole.JUDGE: s.model_judge,
    }[role]

    if s.use_dummy_model:
        return DummyChatModel(model=model, role=role)

    kwargs: dict = {
        "model": model,
        "base_url": s.ollama_base_url,
        "temperature": temperature,
    }
    # Only the local qwen3 gets the reasoning switch; cloud models keep their default.
    if role is ModelRole.LOCAL and s.local_reasoning is not None:
        kwargs["reasoning"] = s.local_reasoning
    return ChatOllama(**kwargs)
