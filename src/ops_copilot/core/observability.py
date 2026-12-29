"""Observability helpers built on top of Langfuse.

Three concerns:
  1. **Spans** — `@traced` wraps functions so each graph node appears as a named
     span in Langfuse. When tracing is off the decorator is a no-op.
  2. **Scores** — `score_trace()` attaches a named metric (category, severity,
     source count …) to the current trace. No-op when tracing is off.
  3. **Datasets** — `log_dataset_item()` saves a ticket→response pair to a
     Langfuse dataset for Phase 7 evals. No-op when tracing is off.
"""

from __future__ import annotations

import functools
import logging
from typing import Any, Callable

from langfuse import observe

from ops_copilot.core.tracing import get_langfuse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 1. Traced decorator
# ---------------------------------------------------------------------------

def traced(name: str | None = None, *, as_type: str = "span") -> Callable:
    """Decorator factory: wraps a function in a Langfuse span.

    When tracing is disabled (no Langfuse client), the original function
    runs unmodified — zero overhead.

    Usage::

        @traced("triage")
        def triage_node(state): ...

        @traced("handle_howto", as_type="chain")
        def handle_howto(state): ...
    """
    def decorator(fn: Callable) -> Callable:
        observed_fn = observe(name=name or fn.__name__, as_type=as_type)(fn)

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            if get_langfuse() is not None:
                return observed_fn(*args, **kwargs)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


# ---------------------------------------------------------------------------
# 2. Scores
# ---------------------------------------------------------------------------

def score_trace(name: str, value: float | str, **kwargs: Any) -> None:
    """Attach a score to the current trace. No-op when tracing is off."""
    client = get_langfuse()
    if client is None:
        return
    try:
        client.score_current_trace(name=name, value=value, **kwargs)
    except Exception:
        logger.debug("score_trace(%s) failed — likely no active trace", name)


def score_span(name: str, value: float | str, **kwargs: Any) -> None:
    """Attach a score to the current span. No-op when tracing is off."""
    client = get_langfuse()
    if client is None:
        return
    try:
        client.score_current_span(name=name, value=value, **kwargs)
    except Exception:
        logger.debug("score_span(%s) failed — likely no active span", name)


# ---------------------------------------------------------------------------
# 3. Dataset logging
# ---------------------------------------------------------------------------

_DATASET_NAME = "ops-copilot-tickets"


def ensure_dataset() -> None:
    """Create the eval dataset if it doesn't exist yet."""
    client = get_langfuse()
    if client is None:
        return
    try:
        client.create_dataset(
            name=_DATASET_NAME,
            description="Ticket → triage + response pairs for evaluation",
        )
    except Exception:
        pass


def log_dataset_item(
    *,
    input_data: dict[str, Any],
    output_data: dict[str, Any],
    metadata: dict[str, Any] | None = None,
) -> None:
    """Log a ticket→response pair to the eval dataset. No-op when tracing is off."""
    client = get_langfuse()
    if client is None:
        return
    try:
        trace_id = client.get_current_trace_id()
        client.create_dataset_item(
            dataset_name=_DATASET_NAME,
            input=input_data,
            expected_output=output_data,
            metadata=metadata or {},
            source_trace_id=trace_id,
        )
    except Exception:
        logger.debug("log_dataset_item failed — dataset may not exist yet")
