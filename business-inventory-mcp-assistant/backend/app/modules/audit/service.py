from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import request_id_var
from app.core.security import Actor, Perm
from app.database.models import AuditLog, User
from app.database.session import read_session
from app.utils.sql import paginate
from app.schemas.common import page_result


def audit(db: Session, actor: Actor, action: str, entity_type: str, entity_id: int | None,
          detail: dict | None = None) -> None:
    """Written inside the caller's transaction, so it commits or rolls back with the change."""
    db.add(AuditLog(user_id=actor.user_id, action=action, entity_type=entity_type, entity_id=entity_id,
                    detail=detail or {}, request_id=request_id_var.get()))


def list_audit_logs(actor: Actor, page: int = 1, page_size: int = 30) -> dict:
    actor.require(Perm.USERS_MANAGE)
    with read_session() as db:
        stmt = select(AuditLog, User.username).join(User).order_by(AuditLog.id.desc())
        rows, total = paginate(db, stmt, page, page_size)
        items = [{"id": a.id, "user": name, "action": a.action, "entity_type": a.entity_type,
                  "entity_id": a.entity_id, "detail": a.detail, "at": a.created_at.isoformat()}
                 for a, name in rows]
        return page_result(items, total, page, page_size)
