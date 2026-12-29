"""Step 2a: index runbooks into the vector store.

    uv run python scripts/step2_index.py                      # real embeddings
    USE_DUMMY_MODEL=true uv run python scripts/step2_index.py  # dummy embeddings

Run once after adding or editing runbooks. The vector store persists to
data/vectorstore/ so you don't need to re-index before every query.
"""

from ops_copilot.rag.store import build_vectorstore

if __name__ == "__main__":
    store = build_vectorstore()
    count = store._collection.count()
    print(f"\nDone. {count} chunks in the vector store.")
    print("Now run: uv run python scripts/step2_rag.py")
