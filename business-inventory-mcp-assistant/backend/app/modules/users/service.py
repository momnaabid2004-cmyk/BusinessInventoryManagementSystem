"""Login sessions and user administration."""
import uuid
from datetime import timedelta

from pydantic import Field
from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.core.exceptions import Conflict, NotFound, Unauthorized, ValidationFailed
from app.core.security import (Actor, Perm, create_token, decode_token, hash_password, hash_token,
                               new_refresh_token, verify_password)
from app.database.base import utcnow
from app.database.models import RefreshSession, User
from app.database.session import read_session, retry_on_lock, write_session
from app.modules.audit.service import audit
from app.schemas.common import Input

_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


class LoginRequest(Input):
    model_config = {"extra": "forbid", "str_strip_whitespace": False}
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class UserCreate(Input):
    model_config = {"extra": "forbid", "str_strip_whitespace": False}
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.\-]+$")
    full_name: str = Field("", max_length=120)
    password: str = Field(min_length=10, max_length=200)
    role: str = Field(pattern="^(admin|manager|staff)$")


class UserUpdate(Input):
    model_config = {"extra": "forbid", "str_strip_whitespace": False}
    full_name: str | None = Field(None, max_length=120)
    role: str | None = Field(None, pattern="^(admin|manager|staff)$")
    is_active: bool | None = None
    password: str | None = Field(None, min_length=10, max_length=200)


class PasswordChange(Input):
    model_config = {"extra": "forbid", "str_strip_whitespace": False}
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


def user_view(u: User) -> dict:
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role,
            "is_active": u.is_active}


def _tokens(user: User, session_id: str, refresh: str) -> dict:
    lifetime = timedelta(minutes=get_settings().access_token_minutes)
    access = create_token("access", {"sub": str(user.id), "sid": session_id}, lifetime)
    return {"access_token": access, "expires_in": int(lifetime.total_seconds()),
            "refresh_token": f"{session_id}.{refresh}", "user": user_view(user)}


@retry_on_lock
def login(data: LoginRequest) -> dict:
    with read_session() as db:
        user = db.scalar(select(User).where(func.lower(User.username) == data.username.lower()))
    # Always verify a hash so response time does not reveal whether the username exists.
    valid = verify_password(data.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not valid or not user.is_active:
        raise Unauthorized("Wrong username or password")
    refresh, session_id = new_refresh_token(), uuid.uuid4().hex
    with write_session() as db:
        db.add(RefreshSession(
            id=session_id, user_id=user.id, token_hash=hash_token(refresh),
            expires_at=utcnow() + timedelta(days=get_settings().refresh_token_days)))
    return _tokens(user, session_id, refresh)


@retry_on_lock
def refresh(cookie: str) -> dict:
    """Rotate the refresh token. Re-use of an old token revokes the whole session."""
    session_id, _, token = cookie.partition(".")
    new_token, failure = new_refresh_token(), None
    with write_session() as db:
        session = db.get(RefreshSession, session_id)
        if not session or session.revoked_at or session.expires_at < utcnow():
            raise Unauthorized("Session expired, please sign in again")
        user = db.get(User, session.user_id)
        if session.token_hash != hash_token(token) or not user.is_active:
            session.revoked_at = utcnow()  # must commit, so raise after the block
            failure = Unauthorized("Session is no longer valid, please sign in again")
        else:
            session.previous_token_hash, session.token_hash = session.token_hash, hash_token(new_token)
    if failure:
        raise failure
    return _tokens(user, session_id, new_token)


@retry_on_lock
def logout(session_id: str) -> None:
    with write_session() as db:
        db.execute(update(RefreshSession).where(RefreshSession.id == session_id,
                                                RefreshSession.revoked_at.is_(None))
                   .values(revoked_at=utcnow()))


def authenticate(access_token: str) -> tuple[Actor, str]:
    """Return the signed-in actor (role read fresh from the database) and session id."""
    claims = decode_token(access_token, "access")
    with read_session() as db:
        session = db.get(RefreshSession, claims.get("sid", ""))
        user = db.get(User, int(claims["sub"]))
        if not session or session.revoked_at or not user or not user.is_active:
            raise Unauthorized("Session is no longer valid, please sign in again")
        return Actor(user.id, user.username, user.role, can_confirm=True), session.id


def actor_for_username(username: str, *, can_confirm: bool) -> Actor:
    with read_session() as db:
        user = db.scalar(select(User).where(func.lower(User.username) == username.lower()))
        if not user or not user.is_active:
            raise Unauthorized("Unknown or inactive user")
        return Actor(user.id, user.username, user.role, can_confirm=can_confirm)


def list_users(actor: Actor) -> list[dict]:
    actor.require(Perm.USERS_MANAGE)
    with read_session() as db:
        return [user_view(u) for u in db.scalars(select(User).order_by(User.username))]


@retry_on_lock
def create_user(actor: Actor, data: UserCreate) -> dict:
    actor.require(Perm.USERS_MANAGE)
    with write_session() as db:
        if db.scalar(select(User.id).where(func.lower(User.username) == data.username.lower())):
            raise Conflict("That username is taken", code="duplicate")
        user = User(username=data.username, full_name=data.full_name, role=data.role,
                    password_hash=hash_password(data.password))
        db.add(user)
        db.flush()
        audit(db, actor, "user_created", "user", user.id, {"role": data.role})
        return user_view(user)


def _revoke_all(db, user_id: int, keep: str | None = None) -> None:
    stmt = update(RefreshSession).where(RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None))
    if keep:
        stmt = stmt.where(RefreshSession.id != keep)
    db.execute(stmt.values(revoked_at=utcnow()))


@retry_on_lock
def update_user(actor: Actor, user_id: int, data: UserUpdate) -> dict:
    actor.require(Perm.USERS_MANAGE)
    with write_session() as db:
        user = db.get(User, user_id)
        if not user:
            raise NotFound("User not found")
        removes_admin = user.role == "admin" and (data.is_active is False or data.role not in (None, "admin"))
        if removes_admin and db.scalar(select(func.count(User.id)).where(User.role == "admin", User.is_active)) <= 1:
            raise Conflict("The last active admin cannot be demoted or disabled")
        if data.full_name is not None:
            user.full_name = data.full_name
        if data.role:
            user.role = data.role
        if data.is_active is not None:
            user.is_active = data.is_active
        if data.password:
            user.password_hash = hash_password(data.password)
        if data.password or data.is_active is False:
            _revoke_all(db, user.id)
        audit(db, actor, "user_updated", "user", user.id,
              {"fields": sorted(data.model_dump(exclude_none=True))})
        db.flush()
        return user_view(user)


@retry_on_lock
def change_password(actor: Actor, session_id: str, data: PasswordChange) -> None:
    with write_session() as db:
        user = db.get(User, actor.user_id)
        if not verify_password(data.current_password, user.password_hash):
            raise ValidationFailed("Current password is incorrect")
        user.password_hash = hash_password(data.new_password)
        _revoke_all(db, user.id, keep=session_id)
        audit(db, actor, "password_changed", "user", user.id, {})
