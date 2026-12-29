"""Triage classifier chain: ticket text → TriageResult.

    from ops_copilot.triage.chain import build_triage_chain
    chain = build_triage_chain()
    result = chain.invoke({"ticket": "..."}, config={"callbacks": get_callbacks()})
"""

from langchain_core.runnables import Runnable

from ops_copilot.core.llm import ModelRole, get_chat_model
from ops_copilot.triage.prompt import TRIAGE_PROMPT
from ops_copilot.triage.schema import TriageResult


def build_triage_chain(role: ModelRole = ModelRole.MAIN) -> Runnable:
    """Build the LCEL chain: prompt | model.with_structured_output(TriageResult)."""
    llm = get_chat_model(role)
    return TRIAGE_PROMPT | llm.with_structured_output(TriageResult)
