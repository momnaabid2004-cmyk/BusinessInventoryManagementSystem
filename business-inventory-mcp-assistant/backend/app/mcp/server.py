"""MCP server exposing the business tools. Usable by any MCP client.

    python -m app.mcp.server            # transport from MCP_TRANSPORT (default: stdio)

Caller identity (never a tool argument, so a model cannot choose it):
  * a short-lived signed token in the request `_meta.actor_token` (used by the backend), or
  * stdio only: the MCP_ACTOR username from the server's own environment.
Without either, stdio callers get read-only, staff-level access; HTTP callers are rejected.
Every result is JSON: {"ok": true, "data": ...} or {"ok": false, "error": {code, message}}.
"""
import json
import logging
import time

import anyio
from mcp import types
from mcp.server.lowlevel import Server
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.exceptions import DomainError, Unauthorized
from app.core.logging import configure_logging
from app.core.security import Actor, decode_token
from app.database.session import read_session
from app.database.models import User
from app.mcp.registry import load_tools
from app.modules.users.service import actor_for_username

log = logging.getLogger("app.mcp.server")
TOKEN_META_KEY = "actor_token"
ANONYMOUS = Actor(user_id=0, username="anonymous", role="staff")


def resolve_actor(token: str | None, transport: str) -> Actor:
    if token:
        claims = decode_token(token, "mcp")
        with read_session() as db:
            user = db.get(User, int(claims["sub"]))
            if not user or not user.is_active:
                raise Unauthorized("Unknown or inactive user")
            return Actor(user.id, user.username, user.role, can_confirm=bool(claims.get("confirm")))
    settings = get_settings()
    if transport != "stdio":
        raise Unauthorized("An actor token is required")
    if settings.mcp_actor:
        return actor_for_username(settings.mcp_actor, can_confirm=settings.mcp_allow_confirm)
    return ANONYMOUS


def execute_tool(name: str, arguments: dict, actor: Actor) -> dict:
    """Validate, authorise and run one tool. Never raises."""
    started = time.perf_counter()
    spec = load_tools().get(name)
    try:
        if spec is None:
            raise DomainError(f"Unknown tool: {name}", code="unknown_tool")
        if actor.user_id == 0 and spec.kind != "read":
            raise Unauthorized("Write tools need an identified user (set MCP_ACTOR)")
        actor.require(spec.permission)
        data = spec.input_model.model_validate(arguments or {})
        result = {"ok": True, "data": spec.handler(actor, data)}
    except ValidationError as exc:
        problems = [f"{'.'.join(map(str, e['loc'])) or 'arguments'}: {e['msg']}" for e in exc.errors()]
        result = {"ok": False, "error": {"code": "invalid_arguments", "message": "; ".join(problems)}}
    except DomainError as exc:
        result = {"ok": False, "error": exc.as_dict()}
    except Exception:
        log.exception("tool crashed", extra={"tool": name})
        result = {"ok": False, "error": {"code": "internal_error", "message": "The operation failed"}}
    log.info("tool call", extra={
        "tool": name, "user_id": actor.user_id, "status": "ok" if result["ok"] else "error",
        "error_code": None if result["ok"] else result["error"]["code"],
        "duration_ms": round((time.perf_counter() - started) * 1000)})
    return result


def _reply(result: dict) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(result, default=str))],
                                structuredContent=result, isError=not result["ok"])


def build_server(transport: str = "stdio") -> Server:
    server = Server("business-inventory")

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        return [types.Tool(name=s.name, description=s.description, inputSchema=s.input_schema(),
                           annotations=types.ToolAnnotations(readOnlyHint=s.kind in ("read", "confirm")))
                for s in load_tools().values()]

    @server.call_tool(validate_input=False)  # validated by Pydantic in execute_tool
    async def call_tool(name: str, arguments: dict) -> types.CallToolResult:
        meta = server.request_context.meta
        token = getattr(meta, TOKEN_META_KEY, None) if meta else None

        def run():
            try:
                actor = resolve_actor(token, transport)
            except DomainError as exc:
                return {"ok": False, "error": exc.as_dict()}
            return execute_tool(name, arguments, actor)

        return _reply(await anyio.to_thread.run_sync(run))

    return server


async def run_stdio() -> None:
    from mcp.server.stdio import stdio_server

    server = build_server("stdio")
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def run_http() -> None:
    import contextlib

    import uvicorn
    from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
    from starlette.applications import Starlette
    from starlette.routing import Mount

    settings = get_settings()
    manager = StreamableHTTPSessionManager(app=build_server("streamable-http"), stateless=True)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        async with manager.run():
            yield

    async def handle(scope, receive, send):
        await manager.handle_request(scope, receive, send)

    app = Starlette(routes=[Mount("/mcp", app=handle)], lifespan=lifespan)
    uvicorn.run(app, host=settings.mcp_host, port=settings.mcp_port, log_config=None)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    load_tools()
    if settings.mcp_transport == "stdio":
        anyio.run(run_stdio)
    else:
        run_http()


if __name__ == "__main__":
    main()
