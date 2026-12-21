"""Phase 0 health check: is everything this project needs reachable?

    uv run python scripts/check_env.py

Checks: Ollama server, each configured model is pulled (cloud models included),
Langfuse keys + auth. Exit code 1 if anything required is missing.
"""

import sys

import ollama

from ops_copilot.core.config import get_settings
from ops_copilot.core.tracing import get_langfuse

OK, WARN, FAIL = "  [ok]  ", "  [warn]", "  [FAIL]"


def check_ollama() -> bool:
    s = get_settings()
    print(f"Ollama at {s.ollama_base_url}")
    try:
        installed = {m.model for m in ollama.Client(host=s.ollama_base_url).list().models}
    except Exception as exc:  # connection refused, DNS, etc.
        print(f"{FAIL} cannot reach Ollama: {exc}\n         start it with: ollama serve")
        return False
    print(f"{OK} reachable, {len(installed)} models installed")

    all_ok = True
    for role, name in [("main", s.model_main), ("local", s.model_local),
                       ("judge", s.model_judge), ("embed", s.model_embed)]:
        # `ollama list` shows "mxbai-embed-large:latest" for "mxbai-embed-large"
        present = name in installed or f"{name}:latest" in installed
        if present:
            print(f"{OK} {role:<5} {name}")
        else:
            print(f"{FAIL} {role:<5} {name} not pulled -> ollama pull {name}")
            all_ok = False
    if any(n.endswith("-cloud") for n in (s.model_main, s.model_judge)):
        print(f"{WARN} cloud models need `ollama signin` and use your free-tier quota")
    return all_ok


def check_langfuse() -> bool:
    s = get_settings()
    print(f"Langfuse at {s.langfuse_base_url}")
    if not s.tracing_enabled:
        print(f"{WARN} TRACING_ENABLED=false, skipping (runs will be untraced)")
        return True
    if not s.langfuse_configured:
        print(f"{FAIL} LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY empty in .env")
        return False
    try:
        ok = get_langfuse().auth_check()
    except Exception as exc:
        print(f"{FAIL} {exc}\n         is it running? docker compose ps (in infra/langfuse/langfuse)")
        return False
    print(f"{OK if ok else FAIL} auth_check={ok}")
    return ok


if __name__ == "__main__":
    results = [check_ollama(), check_langfuse()]
    sys.exit(0 if all(results) else 1)
