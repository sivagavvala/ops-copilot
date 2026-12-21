"""Langfuse wiring for LangChain / LangGraph.

Usage everywhere:
    result = chain.invoke(inp, config={"callbacks": get_callbacks()})
    ...
    flush()   # before a short script exits, or traces may be lost

When tracing is disabled or keys are missing, `get_callbacks()` returns [] and
the code runs exactly the same, just untraced.
"""

from functools import lru_cache

from langfuse import Langfuse
from langfuse.langchain import CallbackHandler

from ops_copilot.core.config import get_settings


@lru_cache
def get_langfuse() -> Langfuse | None:
    s = get_settings()
    if not (s.tracing_enabled and s.langfuse_configured):
        return None
    # Explicit args rather than relying on os.environ: pydantic-settings reads
    # .env without exporting it, so the SDK would not see those values otherwise.
    return Langfuse(
        public_key=s.langfuse_public_key,
        secret_key=s.langfuse_secret_key,
        base_url=s.langfuse_base_url,
    )


def get_callbacks() -> list[CallbackHandler]:
    """A fresh handler per call, so each invoke becomes its own trace."""
    client = get_langfuse()
    if client is None:
        return []
    return [CallbackHandler(public_key=get_settings().langfuse_public_key)]


def flush() -> None:
    client = get_langfuse()
    if client is not None:
        client.flush()
