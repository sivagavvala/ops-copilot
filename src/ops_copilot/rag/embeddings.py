"""Embedding model factory.

Returns OllamaEmbeddings (mxbai-embed-large by default) or a deterministic
dummy that works offline.  Follows the same USE_DUMMY_MODEL flag as llm.py.
"""

from functools import lru_cache

from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings

from ops_copilot.core.config import get_settings


class DummyEmbeddings(Embeddings):
    """Deterministic embeddings for offline testing.

    Returns a fixed-length vector derived from the text's hash so that
    identical texts always get identical vectors (repeatable retrieval).
    """

    def __init__(self, dimensions: int = 64) -> None:
        self.dimensions = dimensions

    def _hash_to_vector(self, text: str) -> list[float]:
        h = hash(text)
        return [((h >> i) & 0xFF) / 255.0 for i in range(self.dimensions)]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_to_vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._hash_to_vector(text)


@lru_cache
def get_embeddings() -> Embeddings:
    s = get_settings()
    if s.use_dummy_model:
        return DummyEmbeddings()
    return OllamaEmbeddings(
        model=s.model_embed,
        base_url=s.ollama_base_url,
    )
