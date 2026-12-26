"""Graph nodes. The signed-in actor travels in a context variable, never in checkpointed state."""
import json
import logging
from contextvars import ContextVar
from dataclasses import dataclass

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage

from app.core.security import Actor
from app.graph.presentation import block_for
from app.graph.state import AgentState
from app.llm.prompts import system_prompt
from app.mcp.client import MCPClient
from app.mcp.registry import load_tools

log = logging.getLogger(__name__)
HISTORY_LIMIT = 40


@dataclass(frozen=True)
class TurnContext:
    actor: Actor
    business: dict


turn_context: ContextVar[TurnContext] = ContextVar("turn_context")


def inline_refs(schema: dict) -> dict:
    """Inline $ref definitions; some model providers do not accept them in tool schemas."""
    definitions = schema.get("$defs", {})

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                extra = {k: v for k, v in node.items() if k != "$ref"}
                return walk(definitions[node["$ref"].split("/")[-1]] | extra)
            return {k: walk(v) for k, v in node.items() if k != "$defs"}
        return [walk(v) for v in node] if isinstance(node, list) else node

    return walk(schema)


def tools_for_model(mcp_tools: list, actor: Actor) -> list[dict]:
    """Only offer tools this role may use, and never the confirmation tool."""
    specs = load_tools()
    return [{"type": "function", "function": {
        "name": t.name, "description": t.description, "parameters": inline_refs(t.inputSchema)}}
        for t in mcp_tools
        if t.name in specs and specs[t.name].kind != "commit" and actor.can(specs[t.name].permission)]


def prepare_history(messages: list[AnyMessage]) -> list[AnyMessage]:
    """Keep recent turns, starting at a user message, and repair any unanswered tool calls
    left behind by an interrupted turn."""
    if len(messages) > HISTORY_LIMIT:
        cut = len(messages) - HISTORY_LIMIT
        while cut < len(messages) and not isinstance(messages[cut], HumanMessage):
            cut += 1
        if cut == len(messages):  # one very long turn: keep all of it
            cut = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        messages = messages[cut:]
    answered = {m.tool_call_id for m in messages if isinstance(m, ToolMessage)}
    repaired = []
    for message in messages:
        repaired.append(message)
        if isinstance(message, AIMessage):
            repaired += [ToolMessage("The request was interrupted; result unknown.", tool_call_id=c["id"],
                                     name=c["name"]) for c in message.tool_calls if c["id"] not in answered]
    return repaired


def make_agent_node(llm, client: MCPClient):
    async def agent(state: AgentState):
        context = turn_context.get()
        tools = tools_for_model(await client.list_tools(), context.actor)
        prompt = system_prompt(business=context.business, username=context.actor.username,
                               role=context.actor.role)
        reply = await llm.bind_tools(tools).ainvoke(
            [SystemMessage(prompt), *prepare_history(state["messages"])])
        return {"messages": [reply]}
    return agent


def make_tool_node(client: MCPClient):
    async def run_tools(state: AgentState):
        actor = turn_context.get().actor
        # The assistant acts for the user but can never confirm on their behalf.
        assistant = Actor(actor.user_id, actor.username, actor.role, can_confirm=False)
        messages, blocks, confirmations = [], list(state["blocks"]), list(state["confirmations"])
        specs = load_tools()
        for call in state["messages"][-1].tool_calls:
            spec = specs.get(call["name"])
            if spec is None or spec.kind == "commit":
                result = {"ok": False, "error": {"code": "unknown_tool", "message": "Tool not available"}}
            else:
                result = await client.call(spec.name, call["args"], assistant, retry=spec.kind == "read")
            if result["ok"]:
                data = result["data"]
                if spec.kind == "confirm":
                    confirmations.append(data)
                    result = {"ok": True, "data": {"status": "awaiting_user_confirmation",
                                                   "preview": data["preview"]}}
                elif block := block_for(spec.name, data):
                    blocks.append(block)
            messages.append(ToolMessage(json.dumps(result, default=str), tool_call_id=call["id"],
                                        name=call["name"], status="success" if result["ok"] else "error"))
        return {"messages": messages, "blocks": blocks, "confirmations": confirmations,
                "tool_rounds": state["tool_rounds"] + 1}
    return run_tools


async def stop_at_limit(state: AgentState):
    """Answer the pending tool calls so the history stays valid, then end the turn."""
    calls = state["messages"][-1].tool_calls
    messages = [ToolMessage("Not run: tool-call limit reached.", tool_call_id=c["id"], name=c["name"],
                            status="error") for c in calls]
    messages.append(AIMessage("I could not finish this within the allowed number of steps. "
                              "Please narrow the question and try again."))
    return {"messages": messages}
