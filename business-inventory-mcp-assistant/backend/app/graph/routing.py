from langgraph.graph import END

from app.graph.state import AgentState


def make_router(max_tool_rounds: int):
    def route(state: AgentState) -> str:
        if not getattr(state["messages"][-1], "tool_calls", None):
            return END
        return "limit" if state["tool_rounds"] >= max_tool_rounds else "tools"
    return route
