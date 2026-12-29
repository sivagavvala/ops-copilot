"""Offline tests for the RAG pipeline (no Ollama needed)."""

import pytest

from ops_copilot.core import config, llm, tracing
from ops_copilot.rag.embeddings import DummyEmbeddings, get_embeddings


@pytest.fixture(autouse=True)
def clean_caches(monkeypatch, tmp_path):
    monkeypatch.setitem(config.Settings.model_config, "env_file", tmp_path / "missing.env")
    monkeypatch.setenv("USE_DUMMY_MODEL", "true")
    for var in ["MODEL_MAIN", "MODEL_LOCAL", "MODEL_JUDGE", "LOCAL_REASONING",
                "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "TRACING_ENABLED"]:
        monkeypatch.delenv(var, raising=False)
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse, get_embeddings):
        fn.cache_clear()
    yield
    for fn in (config.get_settings, llm.get_chat_model, tracing.get_langfuse, get_embeddings):
        fn.cache_clear()


# --- embeddings ---

def test_dummy_embeddings_deterministic():
    emb = DummyEmbeddings()
    v1 = emb.embed_query("hello")
    v2 = emb.embed_query("hello")
    v3 = emb.embed_query("different text")
    assert v1 == v2
    assert v1 != v3


def test_dummy_embeddings_dimensions():
    emb = DummyEmbeddings(dimensions=32)
    assert len(emb.embed_query("test")) == 32


def test_dummy_embeddings_returned_when_flag_set():
    emb = get_embeddings()
    assert isinstance(emb, DummyEmbeddings)


# --- document loading and splitting ---

def test_load_runbooks():
    from ops_copilot.rag.store import load_runbooks, RUNBOOKS_DIR
    docs = load_runbooks(RUNBOOKS_DIR)
    assert len(docs) >= 5
    assert all(d.metadata["source"].endswith(".md") for d in docs)


def test_split_produces_chunks():
    from ops_copilot.rag.store import load_runbooks, split_documents
    docs = load_runbooks()
    chunks = split_documents(docs)
    assert len(chunks) > len(docs)
    assert all(len(c.page_content) <= 600 for c in chunks)  # chunk_size + some overlap


# --- vector store ---

def test_build_and_retrieve(tmp_path):
    from ops_copilot.rag.store import build_vectorstore, RUNBOOKS_DIR
    from langchain_chroma import Chroma
    store = build_vectorstore(runbooks_dir=RUNBOOKS_DIR, persist_dir=tmp_path / "vs")
    assert isinstance(store, Chroma)
    retriever = store.as_retriever(search_kwargs={"k": 2})
    docs = retriever.invoke("VPN token")
    assert len(docs) == 2
    assert all(hasattr(d, "page_content") for d in docs)


# --- rag chain ---

def test_rag_chain_returns_answer_and_sources(tmp_path):
    from ops_copilot.rag.store import build_vectorstore, RUNBOOKS_DIR
    build_vectorstore(runbooks_dir=RUNBOOKS_DIR, persist_dir=tmp_path / "vs")

    from ops_copilot.rag import chain as rag_chain_mod
    from ops_copilot.rag.store import COLLECTION_NAME
    from langchain_chroma import Chroma

    store = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=str(tmp_path / "vs"),
    )
    retriever = store.as_retriever(search_kwargs={"k": 4})

    # Manually build the chain with our test retriever
    llm_model = llm.get_chat_model()
    from langchain_core.output_parsers import StrOutputParser

    def test_chain(inputs):
        question = inputs["question"]
        docs = retriever.invoke(question)
        context = rag_chain_mod._format_docs(docs)
        sources = list({d.metadata.get("source", "unknown") for d in docs})
        answer_chain = rag_chain_mod.RAG_PROMPT | llm_model | StrOutputParser()
        answer = answer_chain.invoke({"context": context, "question": question})
        return {"answer": answer, "sources": sources}

    result = test_chain({"question": "How do I reset my VPN?"})
    assert "answer" in result
    assert "sources" in result
    assert isinstance(result["sources"], list)
    assert len(result["answer"]) > 0
