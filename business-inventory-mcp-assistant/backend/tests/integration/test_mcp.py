from datetime import timedelta

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from app.core.security import Actor, create_token
from app.mcp.client import MCPClient
from app.mcp.server import build_server, execute_tool, resolve_actor
from tests.conftest import stock

ANON = Actor(0, "anonymous", "staff")


def test_success_and_error_results(shop, staff):
    assert execute_tool("check_stock", {"sku": "APPLE"}, staff)["data"]["stock"] == 10
    for name, args, code in [
        ("check_stock", {"sku": "NOPE"}, "not_found"),
        ("check_stock", {"sku": "APPLE", "extra": 1}, "invalid_arguments"),
        ("record_sale", {"items": [{"sku": "APPLE", "quantity": 0}]}, "invalid_arguments"),
        ("record_sale", {"items": [{"sku": "APPLE", "quantity": 99}]}, "insufficient_stock"),
        ("generate_sales_summary", {"start_date": "not-a-date"}, "invalid_arguments"),
        ("create_purchase_order", {"supplier_id": 1, "items": [{"sku": "BULB", "quantity": 1}]}, "forbidden"),
        ("run_sql", {"q": "DROP TABLE products"}, "unknown_tool"),
    ]:
        result = execute_tool(name, args, staff)
        assert not result["ok"] and result["error"]["code"] == code, (name, result)


def test_anonymous_client_is_read_only(shop):
    assert execute_tool("search_products", {}, ANON)["ok"]
    result = execute_tool("record_sale", {"items": [{"sku": "APPLE", "quantity": 1}]}, ANON)
    assert result["error"]["code"] == "unauthorized"


def test_http_transport_requires_a_token():
    with pytest.raises(Exception, match="actor token"):
        resolve_actor(None, "streamable-http")
    token = create_token("access", {"sub": "1"}, timedelta(minutes=1))
    with pytest.raises(Exception, match="token type"):
        resolve_actor(token, "stdio")


async def test_protocol_round_trip(shop, staff):
    """A plain MCP client can list and call tools."""
    async with create_connected_server_and_client_session(build_server()) as session:
        names = {t.name for t in (await session.list_tools()).tools}
        assert {"search_products", "record_sale", "confirm_action"} <= names
        ok = await session.call_tool("check_stock", {"sku": "APPLE"})
        assert not ok.isError and ok.structuredContent["data"]["stock"] == 10
        bad = await session.call_tool("check_stock", {})
        assert bad.isError


async def test_real_stdio_server_and_confirmation(shop, staff):
    client = MCPClient()
    assistant = Actor(staff.user_id, staff.username, staff.role, can_confirm=False)
    try:
        preview = await client.call("record_sale", {"items": [{"sku": "APPLE", "quantity": 2}]}, assistant)
        assert preview["ok"] and stock("APPLE") == 10
        cid = preview["data"]["confirmation_id"]
        denied = await client.call("confirm_action", {"confirmation_id": cid}, assistant)
        assert denied["error"]["code"] == "forbidden" and stock("APPLE") == 10
        done = await client.call("confirm_action", {"confirmation_id": cid}, staff)
        assert done["ok"] and stock("APPLE") == 8
    finally:
        await client.close()
