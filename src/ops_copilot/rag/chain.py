"""RAG chain: question → retrieve relevant chunks → LLM answer with citations.

    from ops_copilot.rag.chain import build_rag_chain
    chain = build_rag_chain()
    result = chain.invoke({"question": "How do I reset my VPN token?"})
    # result has keys: "answer", "sources"
"""

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from ops_copilot.core.llm import ModelRole, get_chat_model
from ops_copilot.rag.store import get_retriever

RAG_SYSTEM = """\
You are an SRE assistant answering questions using internal runbooks.

Use ONLY the retrieved context below to answer. If the context doesn't contain
enough information, say so — do not make up steps or URLs.

Cite which runbook(s) you used at the end of your answer, e.g. [source: vpn-token-reset.md].

## Retrieved context
{context}\
"""

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", RAG_SYSTEM),
    ("human", "{question}"),
])


def _format_docs(docs: list[Document]) -> str:
    """Format retrieved documents into a single context string."""
    parts = []
    for doc in docs:
        source = doc.metadata.get("source", "unknown")
        parts.append(f"[{source}]\n{doc.page_content}")
    return "\n\n---\n\n".join(parts)


def build_rag_chain(role: ModelRole = ModelRole.MAIN):
    """Build the RAG chain: retrieve → format → prompt → LLM → answer.

    Returns a Runnable that accepts {"question": str} and returns a dict
    with "answer" (str) and "sources" (list of source filenames).
    """
    retriever = get_retriever()
    llm = get_chat_model(role)

    def _retrieve_and_answer(inputs: dict) -> dict:
        question = inputs["question"]
        docs = retriever.invoke(question)
        context = _format_docs(docs)
        sources = list({doc.metadata.get("source", "unknown") for doc in docs})

        answer_chain = RAG_PROMPT | llm | StrOutputParser()
        answer = answer_chain.invoke({"context": context, "question": question})
        return {"answer": answer, "sources": sources, "context": context}

    return _retrieve_and_answer
