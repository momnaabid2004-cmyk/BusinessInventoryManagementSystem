import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Path
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import Field

from app.api.v1.deps import CurrentActor, assistant_of
from app.core.config import get_settings
from app.core.exceptions import DomainError
from app.core.logging import request_id_var
from app.core.ratelimit import limiter
from app.llm.provider import llm_configured
from app.modules.actions import service as actions
from app.schemas.common import Input

router = APIRouter()
log = logging.getLogger(__name__)
CONVERSATION_ID = r"^[A-Za-z0-9\-]{8,64}$"


class ChatRequest(Input):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str = Field(pattern=CONVERSATION_ID)


class ActionRequest(Input):
    conversation_id: str | None = Field(None, pattern=CONVERSATION_ID)


Assistant = Annotated[object, Depends(assistant_of)]


def _check(actor, assistant):
    limiter.check(f"chat:{actor.user_id}", get_settings().chat_rate_limit_per_minute)
    assistant.graph  # fails early with a clear 503 if no LLM is configured


@router.get("/chat/status", tags=["chat"])
def status(actor: CurrentActor):
    return {"available": llm_configured()}


@router.post("/chat", tags=["chat"])
async def chat(body: ChatRequest, actor: CurrentActor, assistant: Assistant):
    _check(actor, assistant)
    async for event in assistant.stream(actor, body.conversation_id, body.message):
        if event["type"] == "final":
            return event


@router.post("/chat/stream", tags=["chat"])
async def chat_stream(body: ChatRequest, actor: CurrentActor, assistant: Assistant):
    """Server-sent events: activity*, then final or error."""
    _check(actor, assistant)
    request_id = request_id_var.get()

    async def events():
        try:
            async for event in assistant.stream(actor, body.conversation_id, body.message):
                yield f"data: {json.dumps(event, default=str)}\n\n"
        except DomainError as exc:
            error = {"type": "error", "error": exc.as_dict() | {"request_id": request_id}}
            yield f"data: {json.dumps(error)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@router.get("/chat/{conversation_id}", tags=["chat"])
async def history(actor: CurrentActor, assistant: Assistant,
                  conversation_id: str = Path(pattern=CONVERSATION_ID)):
    return {"messages": await assistant.history(actor, conversation_id)}


async def _note(assistant, actor, conversation_id, text):
    if not conversation_id:
        return
    try:
        await assistant.note(actor, conversation_id, text)
    except DomainError:  # e.g. the AI key was removed; the confirmed change itself already succeeded
        log.warning("could not add the confirmation to the conversation", exc_info=True)


@router.get("/confirmations/{confirmation_id}", tags=["confirmations"])
def get_confirmation(actor: CurrentActor, confirmation_id: str):
    return actions.get_action(actor, confirmation_id)


@router.post("/confirmations/{confirmation_id}/confirm", tags=["confirmations"])
async def confirm(confirmation_id: str, body: ActionRequest, actor: CurrentActor, assistant: Assistant):
    view = await run_in_threadpool(actions.confirm, actor, confirmation_id)
    result = view["result"] or {}
    reference = ", ".join(f"{k}={result[k]}" for k in ("sale_id", "return_id", "movement_id",
                                                       "purchase_order_id", "total", "refund") if k in result)
    await _note(assistant, actor, body.conversation_id, f"Confirmed by user: {view['title']} ({reference}).")
    return view


@router.post("/confirmations/{confirmation_id}/cancel", tags=["confirmations"])
async def cancel(confirmation_id: str, body: ActionRequest, actor: CurrentActor, assistant: Assistant):
    view = await run_in_threadpool(actions.cancel, actor, confirmation_id)
    await _note(assistant, actor, body.conversation_id, f"Cancelled by user: {view['title']}. Nothing changed.")
    return view
