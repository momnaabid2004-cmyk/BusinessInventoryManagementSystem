import json

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.core.exceptions import ServiceUnavailable
from app.graph.assistant import Assistant
from tests.conftest import count, stock
from tests.fakes import ScriptedLLM, call, memory_client
from app.database.models import Sale

CID = "conversation-1"


async def run(assistant, actor, text="hi", cid=CID):
    events = [e async for e in assistant.stream(actor, cid, text)]
    return events[:-1], events[-1]


async def use(llm, scenario):
    client = memory_client()
    saver = InMemorySaver()
    try:
        return await scenario(Assistant(client, saver, llm), saver)
    finally:
        await client.close()


async def test_answer_without_tools(shop, staff):
    async def scenario(assistant, _):
        activity, final = await run(assistant, staff)
        assert activity == [] and final["reply"] == "Hello" and final["blocks"] == []
    await use(ScriptedLLM(AIMessage("Hello")), scenario)


async def test_tool_result_loops_back_to_model(shop, staff):
    llm = ScriptedLLM(call("check_stock", {"sku": "APPLE"}), AIMessage("You have 10."))

    async def scenario(assistant, saver):
        activity, final = await run(assistant, staff)
        assert activity == [{"type": "activity", "label": "Checking stock..."}]
        assert final["reply"] == "You have 10." and final["blocks"][0]["stats"]["stock"] == 10
        tool_message = llm.seen[1][-1]
        assert isinstance(tool_message, ToolMessage) and json.loads(tool_message.content)["data"]["stock"] == 10
        # follow-up turns keep context, and checkpoints contain no tokens or secrets
        await run(assistant, staff, "and again?")
        assert any(getattr(m, "content", "") == "You have 10." for m in llm.seen[-1])
        saved = await saver.aget_tuple({"configurable": {"thread_id": f"3:{CID}"}})
        assert "eyJ" not in str(saved) and "test-secret" not in str(saved)
    await use(llm, scenario)


async def test_sale_is_only_previewed(shop, staff):
    llm = ScriptedLLM(call("record_sale", {"items": [{"sku": "APPLE", "quantity": 2}]}), AIMessage("Confirm?"))

    async def scenario(assistant, _):
        _, final = await run(assistant, staff)
        assert final["confirmations"][0]["preview"]["total"] == "21.00"
        assert stock("APPLE") == 10 and count(Sale) == 0
    await use(llm, scenario)


async def test_model_cannot_confirm_or_exceed_role(shop, staff):
    llm = ScriptedLLM(call("confirm_action", {"confirmation_id": "0" * 32}),
                      call("get_supplier_details", {"supplier_id": 1}, "c2"), AIMessage("No."))

    async def scenario(assistant, _):
        await run(assistant, staff)
        results = [json.loads(m.content) for m in llm.seen[-1] if isinstance(m, ToolMessage)]
        assert [r["error"]["code"] for r in results] == ["unknown_tool", "forbidden"]
    await use(llm, scenario)


async def test_tool_loop_is_bounded(shop, staff):
    llm = ScriptedLLM(call("list_categories"))  # asks for a tool forever

    async def scenario(assistant, _):
        activity, final = await run(assistant, staff)
        assert "allowed number of steps" in final["reply"]
        assert len(llm.seen) == 7 and len(activity) == 7  # 6 tool rounds + the refused request
    await use(llm, scenario)


async def test_llm_errors_are_controlled(shop, staff):
    async def scenario(assistant, _):
        try:
            await run(assistant, staff)
        except ServiceUnavailable as error:
            assert error.code == "llm_rate_limited" and "secret" not in error.message
        else:
            raise AssertionError("expected an error")
    await use(ScriptedLLM(RuntimeError("429 rate limit, key=secret")), scenario)


async def test_conversations_are_private(shop, staff, admin):
    async def scenario(assistant, _):
        await run(assistant, staff, "my question")
        assert len(await assistant.history(staff, CID)) == 2
        assert await assistant.history(admin, CID) == []
    await use(ScriptedLLM(AIMessage("ok")), scenario)
