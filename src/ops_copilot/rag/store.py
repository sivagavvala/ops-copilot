"""Vector store: load runbooks, split, embed, persist to ChromaDB.

Two entry points:
  build_vectorstore()  — index runbooks into Chroma (run once via step2_index.py)
  get_retriever()      — load existing store and return a retriever for querying
"""

import shutil
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_text_splitters import RecursiveCharacterTextSplitter

from ops_copilot.core.config import REPO_ROOT
from ops_copilot.rag.embeddings import get_embeddings

RUNBOOKS_DIR = REPO_ROOT / "data" / "runbooks"
VECTORSTORE_DIR = REPO_ROOT / "data" / "vectorstore"
COLLECTION_NAME = "runbooks"


def load_runbooks(runbooks_dir: Path = RUNBOOKS_DIR) -> list[Document]:
    """Load all .md files from the runbooks directory as LangChain Documents."""
    docs = []
    for path in sorted(runbooks_dir.glob("*.md")):
        text = path.read_text()
        docs.append(Document(
            page_content=text,
            metadata={"source": path.name},
        ))
    return docs


def split_documents(docs: list[Document]) -> list[Document]:
    """Split documents into chunks suitable for embedding.

    chunk_size=500 and chunk_overlap=100 keeps each chunk focused on one
    section while preserving context across boundaries.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100,
        separators=["\n## ", "\n### ", "\n\n", "\n", " "],
    )
    return splitter.split_documents(docs)


def build_vectorstore(
    runbooks_dir: Path | None = None,
    persist_dir: Path | None = None,
) -> Chroma:
    """Load runbooks, split, embed, and persist to ChromaDB.

    Safe to re-run: wipes the existing store first to avoid dimension
    mismatches when switching between real and dummy embeddings.
    """
    if runbooks_dir is None:
        runbooks_dir = RUNBOOKS_DIR
    if persist_dir is None:
        persist_dir = VECTORSTORE_DIR
    if persist_dir.exists():
        shutil.rmtree(persist_dir)

    docs = load_runbooks(runbooks_dir)
    chunks = split_documents(docs)
    print(f"Loaded {len(docs)} runbooks → {len(chunks)} chunks")

    store = Chroma.from_documents(
        documents=chunks,
        embedding=get_embeddings(),
        collection_name=COLLECTION_NAME,
        persist_directory=str(persist_dir),
    )
    print(f"Indexed into {persist_dir}")
    return store


def get_retriever(
    persist_dir: Path | None = None,
    k: int = 4,
) -> VectorStoreRetriever:
    """Load an existing ChromaDB store and return a retriever."""
    if persist_dir is None:
        persist_dir = VECTORSTORE_DIR
    store = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=str(persist_dir),
    )
    return store.as_retriever(search_kwargs={"k": k})
