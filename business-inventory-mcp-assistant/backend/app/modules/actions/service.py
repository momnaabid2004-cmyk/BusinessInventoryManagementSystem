"""Two-step confirmation for consequential writes.

propose(): runs the real operation in a transaction and rolls it back, giving an exact preview.
confirm(): runs it for real, once. Repeating a confirm returns the stored result (idempotent).
"""
import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Conflict, DomainError, Forbidden, NotFound
from app.core.security import Actor, Perm
from app.database.base import utcnow
from app.database.models import IdempotencyKey, PendingAction
from app.database.session import read_session, retry_on_lock, write_session
from app.modules.inventory import service as inventory
from app.modules.inventory.schemas import MovementReversal, StockAdjustment
from app.modules.purchasing import service as purchasing
from app.modules.purchasing.schemas import ReceiveOrder
from app.modules.returns import service as returns
from app.modules.returns.schemas import ReturnCreate, SaleCancel
from app.modules.sales import service as sales
from app.modules.sales.schemas import SaleCreate


@dataclass(frozen=True)
class ActionType:
    schema: type[BaseModel]
    execute: Callable[[Session, Actor, BaseModel], dict]
    permission: Perm
    title: str


ACTIONS: dict[str, ActionType] = {
    "record_sale": ActionType(SaleCreate, sales.record_sale, Perm.SALES_CREATE, "Record sale"),
    "record_return": ActionType(ReturnCreate, returns.record_return, Perm.RETURNS_WRITE, "Record return"),
    "cancel_sale": ActionType(SaleCancel, returns.cancel_sale, Perm.RETURNS_WRITE, "Cancel sale"),
    "adjust_stock": ActionType(StockAdjustment, inventory.adjust_stock, Perm.INVENTORY_WRITE, "Adjust stock"),
    "reverse_movement": ActionType(MovementReversal, inventory.reverse_movement, Perm.INVENTORY_WRITE,
                                   "Reverse stock entry"),
    "receive_purchase_order": ActionType(ReceiveOrder, purchasing.receive_order, Perm.PURCHASES_WRITE,
                                         "Receive purchase order"),
}


class _Rollback(Exception):
    def __init__(self, result):
        self.result = result


@retry_on_lock
def _dry_run(spec: ActionType, actor: Actor, data: BaseModel) -> dict:
    try:
        with write_session() as db:
            raise _Rollback(spec.execute(db, actor, data))
    except _Rollback as rollback:
        return rollback.result


@retry_on_lock
def execute_now(action_type: str, actor: Actor, data: BaseModel, idempotency_key: str | None = None) -> dict:
    """For direct user actions from forms (the form itself is the confirmation).
    With an Idempotency-Key, a retried request returns the first result instead of writing again."""
    spec = ACTIONS[action_type]
    actor.require(spec.permission)
    digest = hashlib.sha256(json.dumps([action_type, data.model_dump(mode="json")],
                                       sort_keys=True).encode()).hexdigest()
    with write_session() as db:
        if idempotency_key:
            stored = db.get(IdempotencyKey, (actor.user_id, idempotency_key))
            if stored:
                if stored.request_hash != digest:
                    raise Conflict("This Idempotency-Key was already used for a different request")
                return stored.response
        result = spec.execute(db, actor, data)
        if idempotency_key:
            db.add(IdempotencyKey(user_id=actor.user_id, key=idempotency_key, request_hash=digest,
                                  response=result))
        return result


def _view(a: PendingAction) -> dict:
    return {"confirmation_id": a.id, "action": a.action_type, "title": ACTIONS[a.action_type].title,
            "status": a.status, "preview": a.preview, "result": a.result,
            "expires_at": a.expires_at.isoformat()}


def propose(actor: Actor, action_type: str, data: BaseModel) -> dict:
    spec = ACTIONS[action_type]
    actor.require(spec.permission)
    preview = _dry_run(spec, actor, data)
    # Ids and times assigned during a rolled-back preview are meaningless: drop them.
    hidden = {"sale_id", "return_id", "movement_id", "at", "local_time", "sale_item_id"}
    if action_type in ("record_return", "cancel_sale"):
        hidden -= {"sale_id"}
    preview = _strip(preview, hidden)
    ttl = timedelta(minutes=get_settings().confirmation_ttl_minutes)

    @retry_on_lock
    def save():
        with write_session() as db:
            action = PendingAction(id=uuid.uuid4().hex, user_id=actor.user_id, action_type=action_type,
                                   payload=data.model_dump(mode="json"), preview=preview,
                                   expires_at=utcnow() + ttl, status="pending")
            db.add(action)
            db.flush()
            return _view(action)
    return save()


def _strip(value, hidden):
    if isinstance(value, dict):
        return {k: _strip(v, hidden) for k, v in value.items() if k not in hidden}
    if isinstance(value, list):
        return [_strip(v, hidden) for v in value]
    return value


def _owned(db: Session, actor: Actor, action_id: str) -> PendingAction:
    action = db.get(PendingAction, action_id)
    if not action or action.user_id != actor.user_id:  # do not reveal other users' actions
        raise NotFound("Confirmation not found")
    return action


def get_action(actor: Actor, action_id: str) -> dict:
    with read_session() as db:
        return _view(_owned(db, actor, action_id))


@retry_on_lock
def confirm(actor: Actor, action_id: str) -> dict:
    if not actor.can_confirm:
        raise Forbidden("Confirmation must come from the signed-in user, not from the assistant")
    try:
        with write_session() as db:
            action = _owned(db, actor, action_id)
            if action.status == "executed":
                return _view(action)
            if action.status != "pending":
                raise Conflict(f"This request was already {action.status}")
            if action.expires_at < utcnow():
                raise Conflict("This confirmation has expired, please start again")
            spec = ACTIONS[action.action_type]
            actor.require(spec.permission)
            result = spec.execute(db, actor, spec.schema.model_validate(action.payload))
            for key in ("total", "refund"):
                if key in action.preview and result.get(key) != action.preview[key]:
                    raise Conflict("Prices changed since the preview, please review and try again")
            action.status, action.result = "executed", result
            db.flush()
            return _view(action)
    except DomainError as error:
        with write_session() as db:
            action = db.get(PendingAction, action_id)
            if action and action.user_id == actor.user_id and action.status == "pending":
                action.status, action.result = "failed", {"error": error.as_dict()}
        raise


@retry_on_lock
def cancel(actor: Actor, action_id: str) -> dict:
    with write_session() as db:
        action = _owned(db, actor, action_id)
        if action.status == "pending":
            action.status = "cancelled"
        db.flush()
        return _view(action)
