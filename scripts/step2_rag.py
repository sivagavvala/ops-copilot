"""Step 2b: query the RAG chain with sample questions.

    uv run python scripts/step2_rag.py                      # real model + embeddings
    USE_DUMMY_MODEL=true uv run python scripts/step2_rag.py  # dummy mode

Requires the vector store to be built first (step2_index.py).

What to look at in Langfuse (Tracing -> Traces):
  - the retriever step: which chunks were retrieved
  - the LLM generation: how it used the context to answer
  - compare answers from main vs local models
"""

import sys

from langfuse import propagate_attributes

from ops_copilot.core.llm import ModelRole
from ops_copilot.core.tracing import flush, get_callbacks
from ops_copilot.rag.chain import build_rag_chain

QUESTIONS = [
    "How do I reset my VPN token?",
    "What's the SSH command to connect through the bastion host?",
    "How do I roll back a bad deployment?",
    "How do I request access to the production database?",
    "How do I set up monitoring alerts for my service?",
    "How do I restart a stuck service?",
]


def run(role: ModelRole) -> None:
    chain = build_rag_chain(role)

    print(f"\n{'=' * 60}")
    print(f"RAG Q&A  |  role={role}  |  {len(QUESTIONS)} questions")
    print(f"{'=' * 60}")

    for i, question in enumerate(QUESTIONS, 1):
        with propagate_attributes(trace_name=f"step2-rag-q{i}", tags=["step2", role]):
            result = chain(
                {"question": question},
            )
        print(f"\n--- Q{i}: {question} ---")
        print(f"  sources: {result['sources']}")
        print(f"  answer:  {result['answer'][:200]}...")


if __name__ == "__main__":
    role = ModelRole(sys.argv[1]) if len(sys.argv) > 1 else ModelRole.MAIN
    try:
        run(role)
    finally:
        flush()
