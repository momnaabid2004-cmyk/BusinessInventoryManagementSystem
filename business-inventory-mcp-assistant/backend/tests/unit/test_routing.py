from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import END

from app.core.security import Actor
from app.graph.nodes import inline_refs, prepare_history, tools_for_model
from app.graph.routing import make_router
from app.mcp.registry import load_tools

CALL = {"name": "check_stock", "args": {}, "id": "c1"}


def test_routing():
    route = make_router(2)
    assert route({"messages": [AIMessage("hi")], "tool_rounds": 0}) == END
    assert route({"messages": [AIMessage("", tool_calls=[CALL])], "tool_rounds": 1}) == "tools"
    assert route({"messages": [AIMessage("", tool_calls=[CALL])], "tool_rounds": 2}) == "limit"


def test_interrupted_tool_calls_are_repaired():
    history = prepare_history([HumanMessage("a"), AIMessage("", tool_calls=[CALL]), HumanMessage("b")])
    assert isinstance(history[2], ToolMessage) and history[2].tool_call_id == "c1"


def test_long_history_starts_at_a_user_message():
    messages = [m for i in range(40) for m in (HumanMessage(str(i)), AIMessage("ok"), AIMessage("ok2"))]
    assert isinstance(prepare_history(messages)[0], HumanMessage)


class _Tool:
    def __init__(self, spec):
        self.name, self.description, self.inputSchema = spec.name, spec.description, spec.input_schema()


def test_model_tools_follow_role_and_never_include_confirm():
    mcp_tools = [_Tool(s) for s in load_tools().values()]
    names = lambda role: {t["function"]["name"] for t in tools_for_model(mcp_tools, Actor(1, "x", role))}
    assert "confirm_action" not in names("admin")
    assert "record_sale" in names("staff") and "create_purchase_order" not in names("staff")
    assert "$ref" not in str([inline_refs(t.inputSchema) for t in mcp_tools])


def test_required_tool_inventory_is_registered():
    required = """search_products get_product_details list_categories check_stock get_inventory_summary
    get_low_stock_products get_out_of_stock_products get_stock_movements record_sale get_sale_details
    search_sales generate_sales_summary get_top_selling_products search_suppliers get_supplier_details
    create_purchase_order get_purchase_order receive_purchase_order record_return adjust_stock""".split()
    assert set(required) <= set(load_tools())
