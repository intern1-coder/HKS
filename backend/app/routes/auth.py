"""Real sign-in, sign-out and profile (A2). Mounted when MOCK_API is off; the contract is the same
as the mock in `system.py` (a test compares the two)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service
from app.config import get_settings
from app.db import get_session
from app.domain.permissions import permissions_for
from app.errors import ApiError
from app.mock.auth import CSRF_HEADER, SESSION_COOKIE  # noqa: F401  (names shared with the mock)
from app.models import User, UserSession
from app.routes.deps import PUBLIC, current_user, endpoint, principal
from app.schemas.auth import LoginRequest, LoginResponse, Me

router = APIRouter()


def me_of(user: User) -> Me:
    return Me(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        permissions=permissions_for(user.role),
    )


@endpoint(
    router,
    "POST",
    "/auth/login",
    perm=PUBLIC,
    tags=["auth"],
    errors=(401, 423),
    response_model=LoginResponse,
    operation_id="login",
    real=True,
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_session)],
) -> LoginResponse:
    """Start a session: sets the HTTP-only session cookie and returns the CSRF token.

    A wrong email, a wrong password and a deactivated account all give the same 401. Five wrong
    passwords lock the account for 15 minutes (423).
    """
    outcome = await service.authenticate(
        db, body.email, body.password, request.headers.get("user-agent")
    )
    await db.commit()  # failed attempts are counted even though the request fails
    if outcome.status == "locked":
        assert outcome.locked_until is not None
        raise ApiError(
            423,
            "account_locked",
            "Too many failed sign-ins; try again in 15 minutes",
            {"locked_until": outcome.locked_until.isoformat()},
        )
    if outcome.status != "ok" or outcome.user is None or outcome.token is None:
        raise ApiError(401, "unauthenticated", "Wrong email or password")
    assert outcome.csrf is not None
    response.set_cookie(
        SESSION_COOKIE,
        outcome.token,
        max_age=int(service.SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
        path="/",
    )
    return LoginResponse(csrf_token=outcome.csrf, user=me_of(outcome.user))


@endpoint(
    router,
    "POST",
    "/auth/logout",
    perm="any",
    status_code=204,
    tags=["auth"],
    operation_id="logout",
    real=True,
)
async def logout(request: Request, db: Annotated[AsyncSession, Depends(get_session)]) -> Response:
    """End the session and clear the cookie."""
    session_id = principal(request).session_id
    await db.execute(delete(UserSession).where(UserSession.id == session_id))
    await db.commit()
    out = Response(status_code=204)
    out.delete_cookie(SESSION_COOKIE, path="/")
    return out


@endpoint(
    router,
    "GET",
    "/me",
    perm="any",
    tags=["auth"],
    response_model=Me,
    operation_id="get_me",
    real=True,
)
async def get_me(request: Request) -> Me:
    """Profile and permission list of the signed-in user."""
    return me_of(current_user(request))
