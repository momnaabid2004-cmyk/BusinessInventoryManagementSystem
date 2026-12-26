"""MCP client used by the agent. Transport details are confined to this module."""
import asyncio
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.core.config import BACKEND_DIR, get_settings
from app.core.exceptions import ServiceUnavailable
from app.core.security import Actor, create_token

log = logging.getLogger(__name__)


@asynccontextmanager
async def open_session():
    """Open an initialised MCP session over the configured transport."""
    settings = get_settings()
    if settings.mcp_transport == "stdio":
        env = dict(os.environ) | {
            "JWT_SECRET": settings.jwt_secret,   # lets the server verify actor tokens
            "MCP_ACTOR": "", "MCP_ALLOW_CONFIRM": "false", "MCP_TRANSPORT": "stdio",
        }
        params = StdioServerParameters(command=sys.executable, args=["-m", "app.mcp.server"],
                                       cwd=str(BACKEND_DIR), env=env)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    else:
        from mcp.client.streamable_http import streamable_http_client

        async with streamable_http_client(settings.mcp_server_url) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


class MCPClient:
    """Keeps one session alive in its own task and reconnects when the transport fails."""

    def __init__(self, session_factory=open_session):
        self._factory = session_factory
        self._session: ClientSession | None = None
        self._task: asyncio.Task | None = None
        self._stop: asyncio.Event | None = None
        self._lock = asyncio.Lock()
        self._tools: list | None = None

    async def _serve(self, ready: asyncio.Future, stop: asyncio.Event):
        try:
            async with self._factory() as session:
                self._session = session
                ready.set_result(None)
                await stop.wait()
        except BaseException as exc:
            if not ready.done():
                ready.set_exception(exc)
            elif not isinstance(exc, asyncio.CancelledError):
                log.warning("MCP connection closed unexpectedly", exc_info=True)
        finally:
            self._session = None

    async def _connected(self) -> ClientSession:
        async with self._lock:
            if self._session is None or self._task is None or self._task.done():
                self._stop = asyncio.Event()
                ready = asyncio.get_running_loop().create_future()
                self._task = asyncio.create_task(self._serve(ready, self._stop))
                try:
                    await asyncio.wait_for(ready, get_settings().tool_timeout_seconds)
                except Exception as exc:
                    log.error("could not connect to the MCP server", exc_info=True)
                    await self.close()
                    raise ServiceUnavailable("Business tools are unavailable right now") from exc
            return self._session

    async def close(self) -> None:
        if self._task:
            self._stop.set()
            try:
                await asyncio.wait_for(self._task, 5)
            except (asyncio.TimeoutError, asyncio.CancelledError, Exception):
                self._task.cancel()
        self._task, self._session = None, None

    async def list_tools(self) -> list:
        if self._tools is None:
            session = await self._connected()
            self._tools = (await session.list_tools()).tools
        return self._tools

    async def call(self, name: str, arguments: dict, actor: Actor, *, retry: bool = False) -> dict:
        """Call a tool as `actor`. `retry` must be True only for read-only tools."""
        timeout = get_settings().tool_timeout_seconds
        token = create_token("mcp", {"sub": str(actor.user_id), "confirm": actor.can_confirm},
                             timedelta(seconds=timeout + 30))
        for attempt in range(2 if retry else 1):
            try:
                session = await self._connected()
                result = await asyncio.wait_for(
                    session.call_tool(name, arguments, meta={"actor_token": token}), timeout)
                return json.loads(result.content[0].text)
            except ServiceUnavailable as exc:
                return {"ok": False, "error": exc.as_dict()}
            except asyncio.TimeoutError:
                code, message = "tool_timeout", "The operation timed out"
            except Exception:
                log.error("MCP call failed", extra={"tool": name}, exc_info=True)
                code, message = "mcp_error", "Could not reach the business tools"
                await self.close()
        if not retry:
            message += ". Check whether it was applied before trying again."
        return {"ok": False, "error": {"code": code, "message": message}}
