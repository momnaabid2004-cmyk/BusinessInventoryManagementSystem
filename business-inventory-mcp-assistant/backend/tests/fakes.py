"""A scripted stand-in for the language model (tests only)."""
from contextlib import asynccontextmanager

from langchain_core.messages import AIMessage
from mcp.shared.memory import create_connected_server_and_client_session

from app.mcp.client import MCPClient
from app.mcp.server import build_server


class ScriptedLLM:
    def __init__(self, *replies):
        self.replies, self.seen, self.tools = list(replies), [], []

    def bind_tools(self, tools):
        self.tools = tools
        return self

    async def ainvoke(self, messages):
        self.seen.append(messages)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply.model_copy(update={"id": None})


def call(name, args=None, call_id="c1"):
    return AIMessage("", tool_calls=[{"name": name, "args": args or {}, "id": call_id}])


@asynccontextmanager
async def _memory_session():
    async with create_connected_server_and_client_session(build_server()) as session:
        yield session


def memory_client() -> MCPClient:
    return MCPClient(_memory_session)
