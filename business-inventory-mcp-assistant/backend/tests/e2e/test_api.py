import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.main import create_app
from tests.conftest import PASSWORD, stock
from tests.fakes import ScriptedLLM, call, memory_client


def login(client, username="admin", password=PASSWORD):
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def llm():
    return ScriptedLLM(call("record_sale", {"items": [{"sku": "APPLE", "quantity": 2}]}),
                       AIMessage("Please confirm."))


@pytest.fixture
def client(shop, llm):
    with TestClient(create_app(llm=llm, mcp_client=memory_client())) as test_client:
        yield test_client


def test_auth_session_lifecycle(client):
    assert client.get("/api/v1/products").status_code == 401
    bad = client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401 and bad.json()["error"]["request_id"]
    headers = login(client)
    assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "admin"
    csrf = {"X-Requested-With": "fetch"}
    assert client.post("/api/v1/auth/refresh").status_code == 403
    old_cookie = client.cookies.get("refresh_token")
    assert client.post("/api/v1/auth/refresh", headers=csrf).status_code == 200
    new_cookie = client.cookies.get("refresh_token")
    assert new_cookie != old_cookie
    # replaying a rotated token revokes the whole session
    client.cookies.clear()
    client.cookies.set("refresh_token", old_cookie)
    assert client.post("/api/v1/auth/refresh", headers=csrf).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    headers = login(client)
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


@pytest.mark.parametrize("path", ["/api/v1/suppliers", "/api/v1/purchase-orders", "/api/v1/users",
                                  "/api/v1/audit-logs"])
def test_staff_is_blocked_on_the_server(client, path):
    assert client.get(path, headers=login(client, "staff")).status_code == 403


def test_role_rules(client, shop):
    manager = login(client, "manager")
    assert client.get("/api/v1/users", headers=manager).status_code == 403
    assert client.post("/api/v1/suppliers", headers=manager, json={"name": "Z"}).status_code == 403
    staff = login(client, "staff")
    assert client.put("/api/v1/settings", headers=staff, json={"currency": "USD"}).status_code == 403
    assert client.post("/api/v1/inventory/adjustments", headers=staff,
                       json={"sku": "APPLE", "quantity_change": 1, "reason": "abc"}).status_code == 403


def test_main_read_endpoints(client, shop):
    headers = login(client)
    for path in ["/products", f"/products/{shop['apple']}", "/categories", "/inventory", "/inventory/summary",
                 "/inventory/low-stock", "/inventory/out-of-stock", "/inventory/movements",
                 f"/inventory/{shop['apple']}/stock", "/sales?period=today", "/reports/sales?period=this_month",
                 "/reports/top-products", "/dashboard", "/suppliers", f"/suppliers/{shop['supplier']}",
                 "/purchase-orders", "/settings", "/users", "/audit-logs", "/chat/status"]:
        response = client.get("/api/v1" + path, headers=headers)
        assert response.status_code == 200, (path, response.text)


def test_validation_limits_and_security_headers(client):
    headers = login(client)
    assert client.get("/api/v1/products?page_size=1000", headers=headers).status_code == 422
    assert client.get("/api/v1/sales/999", headers=headers).status_code == 404
    big = client.post("/api/v1/chat", headers=headers, content=b"x" * 70_000)
    assert big.status_code == 413
    long = client.post("/api/v1/chat", headers=headers,
                       json={"message": "x" * 2001, "conversation_id": "abcdefgh"})
    assert long.status_code == 422
    empty = client.post("/api/v1/chat", headers=headers, json={"message": "  ", "conversation_id": "abcdefgh"})
    assert empty.status_code == 422
    assert client.get("/health").headers["x-content-type-options"] == "nosniff"


def test_login_rate_limit(client):
    codes = [client.post("/api/v1/auth/login", json={"username": "a", "password": "b"}).status_code
             for _ in range(12)]
    assert codes[-1] == 429


def test_chat_stream_then_confirm(client):
    headers = login(client, "staff")
    body = {"message": "sell 2 apple juice", "conversation_id": "conv-000001"}
    with client.stream("POST", "/api/v1/chat/stream", json=body, headers=headers) as response:
        events = [json.loads(line[6:]) for line in response.iter_lines() if line.startswith("data: ")]
    assert [e["type"] for e in events] == ["activity", "final"]
    action = events[-1]["confirmations"][0]
    assert stock("APPLE") == 10
    done = client.post(f"/api/v1/confirmations/{action['confirmation_id']}/confirm", headers=headers,
                       json={"conversation_id": "conv-000001"})
    assert done.status_code == 200 and done.json()["status"] == "executed" and stock("APPLE") == 8
    history = client.get("/api/v1/chat/conv-000001", headers=headers).json()["messages"]
    assert history[-1]["text"].startswith("Confirmed by user: Record sale")


def test_chat_without_llm_key(shop):
    with TestClient(create_app(mcp_client=memory_client())) as client:
        headers = login(client)
        response = client.post("/api/v1/chat", headers=headers,
                               json={"message": "hi", "conversation_id": "abcdefgh"})
        assert response.status_code == 503 and response.json()["error"]["code"] == "llm_not_configured"
        assert client.get("/api/v1/products", headers=headers).status_code == 200


def test_user_administration(client):
    admin = login(client)
    created = client.post("/api/v1/users", headers=admin, json={
        "username": "cashier", "password": "Cashier-Pass-1", "role": "staff"})
    assert created.status_code == 201 and "password" not in created.text
    cashier = login(client, "cashier", "Cashier-Pass-1")
    client.patch(f"/api/v1/users/{created.json()['id']}", headers=admin, json={"is_active": False})
    assert client.get("/api/v1/products", headers=cashier).status_code == 401
    assert client.patch("/api/v1/users/1", headers=admin, json={"role": "staff"}).status_code == 409


def test_huge_ids_are_a_client_error(client):
    response = client.get(f"/api/v1/sales/{10**30}", headers=login(client))
    assert response.status_code == 422
