from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """Checkpointed conversation state. No secrets or credentials are ever stored here."""
    messages: Annotated[list[AnyMessage], add_messages]
    tool_rounds: int               # reset on every user turn
    blocks: list[dict]             # structured tables for the UI (this turn)
    confirmations: list[dict]      # previews awaiting the user's Confirm (this turn)
