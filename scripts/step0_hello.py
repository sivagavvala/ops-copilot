"""Step 0: one traced call per model role, timed.

    uv run python scripts/step0_hello.py            # main + local
    uv run python scripts/step0_hello.py main       # just one role

What to look at afterwards in Langfuse (Tracing -> Traces):
  - one trace per role, named "step0-hello-<role>"
  - the ChatOllama generation inside it: input messages, output, latency, model name
  - compare latency: cloud gpt-oss vs local qwen3 on your CPU
"""

import sys
import time

from langchain_core.messages import HumanMessage, SystemMessage
from langfuse import propagate_attributes

from ops_copilot.core.llm import ModelRole, get_chat_model
from ops_copilot.core.tracing import flush, get_callbacks

MESSAGES = [
    SystemMessage("You are an SRE assistant. Answer in at most two sentences."),
    HumanMessage("A service returns HTTP 502 right after a deploy. What is the first thing you check?"),
]


def run(role: ModelRole) -> None:
    llm = get_chat_model(role)
    print(f"\n=== {role} -> {llm.model} ===")
    start = time.perf_counter()
    # propagate_attributes names the trace and tags it, so it's easy to find in the UI
    with propagate_attributes(trace_name=f"step0-hello-{role}", tags=["step0", role]):
        reply = llm.invoke(MESSAGES, config={"callbacks": get_callbacks()})
    print(reply.content)
    print(f"--- {time.perf_counter() - start:.1f}s")


if __name__ == "__main__":
    roles = [ModelRole(sys.argv[1])] if len(sys.argv) > 1 else [ModelRole.MAIN, ModelRole.LOCAL]
    failed = []
    try:
        for r in roles:
            try:
                run(r)
            except Exception as exc:  # one role failing (quota, model missing) shouldn't hide the others
                print(f"!!! {r} failed: {type(exc).__name__}: {exc}")
                failed.append(r)
    finally:
        flush()  # short scripts exit before the background exporter sends traces
    sys.exit(1 if failed else 0)
