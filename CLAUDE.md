# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A learning project: an ops ticket copilot built twice (LangGraph, then CrewAI) with shared RAG, guardrails, tracing and evals. All tools are mocks; all runbooks and tickets are synthetic. Runs on Ollama (local + cloud) with self-hosted Langfuse.

The repo follows a phased roadmap (see README). Each phase adds a capability; `scripts/` has one runnable script per step.

## Commands

```bash
uv sync                                    # install / update deps
uv run pytest                              # all tests (offline, no Ollama/Langfuse)
uv run pytest tests/test_core.py::test_no_callbacks_without_keys  # single test
uv run python scripts/check_env.py         # verify Ollama + Langfuse are reachable
uv run python scripts/step0_hello.py       # first traced call (both roles)
uv run python scripts/step0_hello.py main  # single role
uv run python scripts/step1_triage.py      # triage all sample tickets
uv run python scripts/step2_index.py       # index runbooks into vector store (run once)
uv run python scripts/step2_rag.py         # RAG Q&A over runbooks
uv run python scripts/step3_graph.py       # full LangGraph workflow (all tickets)
uv run python scripts/step5_observe.py     # traced workflow with scores + dataset logging
uv run python scripts/step5_observe.py T-102  # single ticket
bash infra/langfuse/setup.sh               # one-time Langfuse self-host (writes keys to .env)
bash infra/langfuse/stop.sh                # free RAM; data kept
```

No linter or formatter is configured yet. Dependencies are pinned in `pyproject.toml` on purpose — bump one at a time.

## Architecture

### Settings → Model factory → Tracing (the three core modules)

All live in `src/ops_copilot/core/`. Everything else imports from them.

1. **`config.py`** — single `Settings` (pydantic-settings) loaded once via `get_settings()`. Reads `.env` without exporting to the shell, so other modules pass values explicitly instead of relying on `os.environ`.

2. **`llm.py`** — `get_chat_model(role)` returns a `BaseChatModel`. Code always requests a **role** (`ModelRole.MAIN`, `LOCAL`, `JUDGE`), never a model name. Swapping models is a one-line `.env` change. Set `USE_DUMMY_MODEL=true` to get a `DummyChatModel` that skips Ollama entirely — supports both plain chat and `with_structured_output`.

3. **`tracing.py`** — `get_callbacks()` returns a fresh `CallbackHandler` list for each `chain.invoke()`. When tracing is disabled or keys are missing it returns `[]` and nothing else changes. Call `flush()` before short scripts exit or traces are lost.

4. **`observability.py`** — Phase 5 helpers layered on top of Langfuse. `@traced(name)` wraps node functions in Langfuse spans (no-op when tracing is off). `score_trace(name, value)` attaches scores to the current trace. `log_dataset_item()` saves ticket→response pairs to the `ops-copilot-tickets` dataset for future evals.

All four use `@lru_cache` or the Langfuse singleton. Tests **must** call `cache_clear()` on `get_settings`, `get_chat_model`, and `get_langfuse` (the `clean_settings` fixture in `test_core.py` shows the pattern).

### Key conventions

- **Scripts are entrypoints, not library code.** They import from `ops_copilot.core` and are run with `uv run python scripts/<name>.py`.
- **Tests are fully offline.** They monkeypatch env vars and redirect the `.env` path so no running services are needed.
- **Langfuse keys flow explicitly.** `pydantic-settings` reads `.env` but doesn't export it, so the Langfuse SDK gets its keys via constructor args, not env vars.
- **`propagate_attributes`** (from `langfuse`) names traces and tags them in scripts; `get_callbacks()` creates the per-invoke handler.

### Triage classifier (`src/ops_copilot/triage/`)

The Phase 1 module. Takes a ticket string, returns a typed `TriageResult` (category, severity, entities, reasoning).

- **`schema.py`** — `TicketCategory` and `Severity` enums, `TriageResult` Pydantic model. This is both the LLM's structured output contract and the typed interface downstream nodes will consume.
- **`prompt.py`** — `TRIAGE_PROMPT` ChatPromptTemplate with classification instructions. Defines what each category means and severity guidelines.
- **`chain.py`** — `build_triage_chain(role)` returns `TRIAGE_PROMPT | model.with_structured_output(TriageResult)`. The LCEL pipe that ties prompt → model → structured parsing.

Sample tickets live in `data/tickets.json` (one per workflow W1–W6).

### RAG pipeline (`src/ops_copilot/rag/`)

The Phase 2 module. Retrieves relevant runbook chunks and generates cited answers for how-to questions.

- **`embeddings.py`** — `get_embeddings()` factory: `OllamaEmbeddings` (mxbai-embed-large) or `DummyEmbeddings` for offline mode. Also `@lru_cache`; tests must `cache_clear()` it too.
- **`store.py`** — `build_vectorstore()` loads `data/runbooks/*.md`, splits into ~500-char chunks, embeds into ChromaDB at `data/vectorstore/`. `get_retriever()` loads the existing store for querying.
- **`chain.py`** — `build_rag_chain(role)` returns a callable: `{"question": str} → {"answer": str, "sources": list, "context": str}`.

Two-step workflow: **index once** (`step2_index.py`), **query many times** (`step2_rag.py`). Re-index after editing runbooks.

### LangGraph workflow (`src/ops_copilot/graph/`)

The Phase 3 module. A compiled `StateGraph` that triages a ticket, routes to the right handler (W1–W6), and produces a response.

- **`state.py`** — `TicketState` TypedDict. Every field exists because a node writes it and another reads it: `ticket_id`, `ticket_text`, `triage`, `rag_answer`, `rag_sources`, `service_status`, `deploy_info`, `on_call_info`, `rollback_plan`, `approved`, `access_policy`, `response`.
- **`tools.py`** — Mock ops tools reading from `data/fixtures/*.json`. Functions: `check_service_status`, `get_recent_deploys`, `get_on_call`, `check_access_policy`. Plain functions (not `@tool` decorated) — the graph routes, not the LLM.
- **`nodes.py`** — All node functions. `triage_node` (Phase 1 chain), `route_by_category` (conditional edge function), `handle_howto` (Phase 2 RAG), `handle_incident` → `suggest_rollback` → `approval_gate` → `execute_rollback` (4-node incident subflow), `handle_access`, `handle_blocked`, `handle_unknown`, `handle_followup`, `respond`.
- **`workflow.py`** — `build_workflow()` assembles and compiles the graph. `_empty_state()` returns default values for all fields.

Fixtures live in `data/fixtures/` (`services.json`, `policies.json`). The vectorstore must be indexed before running step3 (`step2_index.py`); use the same `USE_DUMMY_MODEL` setting for both.

### Env / secrets

`.env` holds Ollama and Langfuse config (see `.env.example`). `infra/langfuse/setup.sh` generates secrets and writes the Langfuse keys into `.env` automatically. Set `TRACING_ENABLED=false` to skip Langfuse entirely.
