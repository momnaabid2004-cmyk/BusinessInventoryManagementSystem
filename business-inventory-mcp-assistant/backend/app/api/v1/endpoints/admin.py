from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.deps import CurrentActor
from app.modules.audit import service as audit
from app.modules.settings import service as settings
from app.modules.users import service as users
from app.schemas.common import PageQuery

router = APIRouter()


@router.get("/settings", tags=["settings"])
def get_settings_(actor: CurrentActor):
    return settings.get_business_settings(actor)


@router.put("/settings", tags=["settings"])
def update_settings(actor: CurrentActor, body: settings.SettingsUpdate):
    return settings.update_settings(actor, body)


@router.get("/users", tags=["users"])
def list_users(actor: CurrentActor):
    return users.list_users(actor)


@router.post("/users", tags=["users"], status_code=201)
def create_user(actor: CurrentActor, body: users.UserCreate):
    return users.create_user(actor, body)


@router.patch("/users/{user_id}", tags=["users"])
def update_user(actor: CurrentActor, user_id: int, body: users.UserUpdate):
    return users.update_user(actor, user_id, body)


@router.get("/audit-logs", tags=["audit"])
def audit_logs(actor: CurrentActor, q: Annotated[PageQuery, Query()]):
    return audit.list_audit_logs(actor, q.page, q.page_size)
