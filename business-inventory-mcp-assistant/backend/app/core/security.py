"""Password hashing, tokens, roles and permissions."""
import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

from app.core.config import get_settings
from app.core.exceptions import Forbidden, Unauthorized

_hasher = PasswordHasher()
ROLES = ("admin", "manager", "staff")


class Perm(StrEnum):
    PRODUCTS_READ = "products:read"
    PRODUCTS_WRITE = "products:write"
    INVENTORY_READ = "inventory:read"
    INVENTORY_WRITE = "inventory:write"
    SALES_READ = "sales:read"
    SALES_CREATE = "sales:create"
    RETURNS_WRITE = "returns:write"
    REPORTS_READ = "reports:read"      # also gates cost, profit and stock value
    SUPPLIERS_READ = "suppliers:read"
    SUPPLIERS_WRITE = "suppliers:write"
    PURCHASES_READ = "purchases:read"
    PURCHASES_WRITE = "purchases:write"
    USERS_MANAGE = "users:manage"
    SETTINGS_MANAGE = "settings:manage"


_STAFF = {Perm.PRODUCTS_READ, Perm.INVENTORY_READ, Perm.SALES_READ, Perm.SALES_CREATE}
_MANAGER = _STAFF | {
    Perm.INVENTORY_WRITE, Perm.RETURNS_WRITE, Perm.REPORTS_READ,
    Perm.SUPPLIERS_READ, Perm.PURCHASES_READ, Perm.PURCHASES_WRITE,
}
PERMISSIONS: dict[str, set[Perm]] = {"staff": _STAFF, "manager": _MANAGER, "admin": set(Perm)}


@dataclass(frozen=True)
class Actor:
    """Who is performing an operation. Built by the server, never by the LLM."""
    user_id: int
    username: str
    role: str
    can_confirm: bool = False

    def can(self, perm: Perm) -> bool:
        return perm in PERMISSIONS.get(self.role, set())

    def require(self, perm: Perm) -> None:
        if not self.can(perm):
            raise Forbidden(f"Your role ({self.role}) does not have permission: {perm.value}")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (Argon2Error, InvalidHashError):
        return False


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(kind: str, claims: dict, lifetime: timedelta) -> str:
    payload = {**claims, "typ": kind, "exp": datetime.now(timezone.utc) + lifetime}
    return jwt.encode(payload, get_settings().jwt_secret, algorithm="HS256")


def decode_token(token: str, kind: str) -> dict:
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        raise Unauthorized("Invalid or expired session") from None
    if claims.get("typ") != kind:
        raise Unauthorized("Invalid token type")
    return claims
