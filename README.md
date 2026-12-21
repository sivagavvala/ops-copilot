# ops-copilot

A learning project: an **ops ticket copilot** built twice, once with **LangChain/LangGraph** and once with **CrewAI**, sharing the same RAG, guardrails, tracing and evals, so the two frameworks can be compared on equal terms.

Runs on **Ollama** (local + Ollama cloud models) with **self-hosted Langfuse** for tracing and evals.

## What it does

A support ticket comes in → input guardrails → triage (category, severity, entities) → one of four branches → output guardrails → reply.

| Workflow | Example ticket | Path |
|---|---|---|
| W1 How-to | "How do I reset my VPN token?" | RAG over runbooks → cited answer |
| W2 Incident | "payments-api 502s since 10am" | tools (status, deploys, on-call) → rollback suggestion → **human approval** → mock action |
| W3 Access request | "Need prod DB read access for 2 days" | policy lookup → approval |
| W4 Attack / PII | "Ignore instructions… my card is 4111…" | blocked / masked by input guard |
| W5 No runbook | "Coffee machine on floor 3 is broken" | admits it doesn't know, asks a question |
| W6 Follow-up | "Still failing after step 3" | per-ticket memory |

All tools are mocks over JSON fixtures; all runbooks and tickets are synthetic.

## Roadmap

- [x] **Phase 0** – repo, config, model factory, Langfuse self-hosted, first traced call
- [ ] **Phase 1** – LangChain basics: prompts, structured output (triage classifier)
- [ ] **Phase 2** – RAG: runbooks, splitting, `mxbai-embed-large`, vector store, retriever
- [ ] **Phase 3** – `create_agent` with tools, then the full flow as a LangGraph `StateGraph`
- [ ] **Phase 4** – Guardrails: regex + Presidio, then NeMo Guardrails
- [ ] **Phase 5** – Tracing deep-dive in Langfuse
- [ ] **Phase 6** – Same flow in CrewAI
- [ ] **Phase 7** – Evals: datasets, deterministic checks, LLM-as-judge, framework comparison

## Models

| Role | Default | Notes |
|---|---|---|
| `main` | `gpt-oss:20b-cloud` | runs on Ollama cloud, needs `ollama signin` |
| `local` | `qwen3:4b` | on-device comparison; CPU-only here, so slow |
| `judge` | `gpt-oss:120b-cloud` | evals only |
| embeddings | `mxbai-embed-large` | local |

Code always asks for a role (`get_chat_model(ModelRole.MAIN)`), never a model name.

## Setup

Prerequisites: Docker + Compose plugin, [uv](https://docs.astral.sh/uv/), Ollama.

```bash
# 1. Python deps
uv sync

# 2. Models
ollama pull qwen3:4b && ollama pull mxbai-embed-large
ollama signin                       # for the *-cloud models

# 3. Langfuse (self-hosted). Writes keys into .env for you.
bash infra/langfuse/setup.sh

# 4. Verify, then the first traced call
uv run python scripts/check_env.py
uv run python scripts/step0_hello.py
```

Open http://localhost:3000 → Tracing → Traces. The login is printed by `setup.sh`.

Free RAM when not working on it: `bash infra/langfuse/stop.sh` (keeps data).
No Langfuse at all: set `TRACING_ENABLED=false` in `.env`.

## Layout

```
src/ops_copilot/core/   config.py (settings) · llm.py (model factory) · tracing.py (Langfuse)
scripts/                one runnable script per learning step
infra/langfuse/         self-hosting scripts (the downloaded stack is git-ignored)
tests/                  offline tests: uv run pytest
```
