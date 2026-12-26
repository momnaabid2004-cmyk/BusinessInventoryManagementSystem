"""Business settings stored in the database, with environment defaults."""
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import Actor, Perm
from app.database.models import Setting
from app.database.session import read_session, retry_on_lock, write_session
from app.modules.audit.service import audit
from app.schemas.common import Input


class SettingsUpdate(Input):
    business_name: str | None = Field(None, min_length=1, max_length=120)
    currency: str | None = Field(None, pattern=r"^[A-Z]{3}$")
    timezone: str | None = Field(None, max_length=60)
    tax_rate_percent: Decimal | None = Field(None, ge=0, le=100, decimal_places=2)
    allow_backorder: bool | None = None

    @field_validator("timezone")
    @classmethod
    def _timezone(cls, value):
        if value is not None:
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError):
                raise ValueError("Unknown timezone") from None
        return value


def load(db: Session) -> dict:
    env = get_settings()
    stored = {row.key: row.value for row in db.query(Setting)}
    return {
        "business_name": stored.get("business_name", env.business_name),
        "currency": stored.get("currency", env.currency),
        "timezone": stored.get("timezone", env.business_timezone),
        "tax_rate_bps": int(stored.get("tax_rate_bps", 0)),
        "allow_backorder": stored.get("allow_backorder", "false") == "true",
    }


def public_view(values: dict) -> dict:
    data = {k: v for k, v in values.items() if k != "tax_rate_bps"}
    data["tax_rate_percent"] = f"{Decimal(values['tax_rate_bps']) / 100:.2f}"
    return data


def get_business_settings(actor: Actor) -> dict:
    with read_session() as db:
        return public_view(load(db))


@retry_on_lock
def update_settings(actor: Actor, data: SettingsUpdate) -> dict:
    actor.require(Perm.SETTINGS_MANAGE)
    changes = data.model_dump(exclude_none=True)
    if "tax_rate_percent" in changes:
        changes["tax_rate_bps"] = int(changes.pop("tax_rate_percent") * 100)
    if "allow_backorder" in changes:
        changes["allow_backorder"] = "true" if changes["allow_backorder"] else "false"
    with write_session() as db:
        for key, value in changes.items():
            db.merge(Setting(key=key, value=str(value)))
        audit(db, actor, "settings_updated", "settings", None, {k: str(v) for k, v in changes.items()})
        db.flush()
        return public_view(load(db))
