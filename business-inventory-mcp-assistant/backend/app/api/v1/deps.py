from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import Unauthorized
from app.core.security import Actor
from app.modules.users import service as users

bearer = HTTPBearer(auto_error=False)


def current_session(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> tuple[Actor, str]:
    if not credentials:
        raise Unauthorized("Please sign in")
    return users.authenticate(credentials.credentials)


def current_actor(session: Annotated[tuple[Actor, str], Depends(current_session)]) -> Actor:
    return session[0]


CurrentActor = Annotated[Actor, Depends(current_actor)]
CurrentSession = Annotated[tuple[Actor, str], Depends(current_session)]
IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key", min_length=8, max_length=80)]


def assistant_of(request: Request):
    return request.app.state.assistant
