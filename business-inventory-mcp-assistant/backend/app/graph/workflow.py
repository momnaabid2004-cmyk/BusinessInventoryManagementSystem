"""agent -> (tools -> agent)* -> END, with a hard cap on tool rounds."""
from langgraph.graph import END, START, StateGraph

from app.graph.nodes import make_agent_node, make_tool_node, stop_at_limit
from app.graph.routing import make_router
from app.graph.state import AgentState


def build_workflow(llm, client, checkpointer, max_tool_rounds: int):
    graph = StateGraph(AgentState)
    graph.add_node("agent", make_agent_node(llm, client))
    graph.add_node("tools", make_tool_node(client))
    graph.add_node("limit", stop_at_limit)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", make_router(max_tool_rounds), ["tools", "limit", END])
    graph.add_edge("tools", "agent")
    graph.add_edge("limit", END)
    return graph.compile(checkpointer=checkpointer)
