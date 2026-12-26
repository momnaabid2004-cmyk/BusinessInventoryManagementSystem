"""Run one chat turn and report progress as events."""
import asyncio
import logging
from collections import defaultdict

from langchain_core.messages import AIMessage, HumanMessage

from app.core.config import get_settings
from app.core.exceptions import DomainError, ServiceUnavailable
from app.core.security import Actor
from app.graph.nodes import TurnContext, turn_context
from app.graph.workflow import build_workflow
from app.llm.provider import create_chat_model
from app.mcp.registry import load_tools
from app.modules.settings import service as settings_service

log = logging.getLogger(__name__)


def _llm_error(exc: Exception) -> DomainError:
    name = f"{type(exc).__name__} {exc}".lower()
    if "ratelimit" in name or "429" in name or "resourceexhausted" in name or "quota" in name:
        return ServiceUnavailable("The AI provider is rate limiting requests. Try again shortly.",
                                  code="llm_rate_limited")
    if "timeout" in name:
        return ServiceUnavailable("The AI provider took too long. Please try again.", code="llm_timeout")
    return ServiceUnavailable("The assistant could not complete the request. Please try again.",
                              code="assistant_error")


class Assistant:
    def __init__(self, client, checkpointer, llm=None):
        self.client, self.checkpointer, self._llm, self._graph = client, checkpointer, llm, None
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    @property
    def graph(self):
        if self._graph is None:
            self._graph = build_workflow(self._llm or create_chat_model(), self.client, self.checkpointer,
                                         get_settings().max_tool_rounds)
        return self._graph

    @staticmethod
    def _config(actor: Actor, conversation_id: str) -> dict:
        # Thread ids are namespaced by user, so nobody can read another user's conversation.
        return {"configurable": {"thread_id": f"{actor.user_id}:{conversation_id}"}, "recursion_limit": 50}

    async def stream(self, actor: Actor, conversation_id: str, message: str):
        """Yields {"type": "activity"} events and then one {"type": "final"} event."""
        graph = self.graph
        config = self._config(actor, conversation_id)
        business = settings_service.get_business_settings(actor)
        settings = get_settings()
        async with self._locks[config["configurable"]["thread_id"]]:
            token = turn_context.set(TurnContext(actor, business))
            try:
                inputs = {"messages": [HumanMessage(message)], "tool_rounds": 0, "blocks": [],
                          "confirmations": []}
                # One deadline for the whole turn, applied per step so no timeout scope spans a `yield`.
                deadline = asyncio.get_running_loop().time() + settings.llm_timeout_seconds * 2
                updates = graph.astream(inputs, config, stream_mode="updates").__aiter__()
                while True:
                    try:
                        async with asyncio.timeout_at(deadline):
                            update = await anext(updates)
                    except StopAsyncIteration:
                        break
                    for call in getattr((update.get("agent") or {}).get("messages", [None])[-1],
                                        "tool_calls", []):
                        spec = load_tools().get(call["name"])
                        yield {"type": "activity", "label": f"{spec.activity if spec else 'Working'}..."}
                state = (await graph.aget_state(config)).values
            except DomainError:
                raise
            except Exception as exc:
                log.error("chat turn failed", exc_info=True)
                raise _llm_error(exc) from exc
            finally:
                try:
                    turn_context.reset(token)
                except ValueError:  # generator closed from another context (client disconnected)
                    pass
        yield {"type": "final", "conversation_id": conversation_id,
               "reply": str(state["messages"][-1].text), "blocks": state["blocks"],
               "confirmations": state["confirmations"]}

    async def history(self, actor: Actor, conversation_id: str) -> list[dict]:
        saved = await self.checkpointer.aget_tuple(self._config(actor, conversation_id))
        messages = saved.checkpoint["channel_values"].get("messages", []) if saved else []
        return [{"role": "user" if isinstance(m, HumanMessage) else "assistant", "text": str(m.text)}
                for m in messages if isinstance(m, (HumanMessage, AIMessage)) and str(m.text).strip()]

    async def note(self, actor: Actor, conversation_id: str, text: str) -> None:
        """Record a Confirm/Cancel click so follow-up questions have the context."""
        config = self._config(actor, conversation_id)
        if await self.checkpointer.aget_tuple(config):
            async with self._locks[config["configurable"]["thread_id"]]:
                await self.graph.aupdate_state(config, {"messages": [AIMessage(text)]}, as_node="limit")
