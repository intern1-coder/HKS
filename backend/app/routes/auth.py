"""Real sign-in, sign-out and profile (A2). Mounted when MOCK_API is off; the contract is the same
as the mock in `system.py` (a test compares the two)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import security, service
from app.config import get_settings
from app.db import get_session
from app.domain.passwords import password_problems
from app.domain.permissions import permissions_for
from app.errors import ApiError
from app.mock.auth import CSRF_HEADER, SESSION_COOKIE  # noqa: F401  (names shared with the mock)
from app.models import User, UserSession
from app.routes.deps import PUBLIC, current_user, endpoint, principal
from app.schemas.auth import ChangePasswordRequest, LoginRequest, LoginResponse, Me

router = APIRouter()


def me_of(user: User) -> Me:
    return Me(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        permissions=permissions_for(user.role),
        must_change_password=user.must_change_password,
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
    during_password_change=True,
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
    during_password_change=True,
)
async def get_me(request: Request) -> Me:
    """Profile and permission list of the signed-in user."""
    return me_of(current_user(request))


@endpoint(
    router,
    "POST",
    "/auth/change-password",
    perm="any",
    status_code=204,
    errors=(423,),
    tags=["auth"],
    operation_id="change_password",
    real=True,
    during_password_change=True,
)
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    """Change your own password. Needs the current password and a new one that follows the same
    rules as a new account. Ends your other sessions and clears the forced-change flag. A wrong
    current password counts towards the sign-in lockout."""
    who = principal(request)
    user = (
        await db.execute(
            select(User)
            .where(User.id == who.user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    now = service.utcnow()
    if user.locked_until is not None and user.locked_until > now:
        raise ApiError(
            423,
            "account_locked",
            "Too many failed attempts; try again in 15 minutes",
            {"locked_until": user.locked_until.isoformat()},
        )
    if not await security.verify_password_async(user.password_hash, body.current_password):
        user.failed_login_count += 1
        if user.failed_login_count >= service.LOCK_AFTER_FAILURES:
            user.locked_until = now + service.LOCK_FOR
            user.failed_login_count = 0
        await db.commit()
        raise ApiError(
            400,
            "validation_failed",
            "The request is not valid",
            {"fields": [{"field": "current_password", "message": "Wrong password"}]},
        )
    fields = [
        {"field": "new_password", "message": m}
        for m in password_problems(body.new_password, email=user.email)
    ]
    if body.new_password == body.current_password:
        fields.append(
            {"field": "new_password", "message": "must be different from the current one"}
        )
    if fields:
        raise ApiError(400, "validation_failed", "The request is not valid", {"fields": fields})
    user.password_hash = await security.hash_password_async(body.new_password)
    user.must_change_password = False
    user.failed_login_count = 0
    user.locked_until = None
    await db.execute(
        delete(UserSession).where(UserSession.user_id == user.id, UserSession.id != who.session_id)
    )
    await db.commit()
    return Response(status_code=204)
