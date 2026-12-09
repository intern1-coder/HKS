"""Shared route plumbing: authentication, CSRF, permission checks and documented errors.

Order of checks (docs/API.md): session, then CSRF for writes, then the route's permission, and only
then the body is validated, so a forbidden role never learns about field errors.
"""

from collections.abc import Awaitable, Callable, Sequence
from typing import Annotated, Any, NamedTuple
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, Security
from fastapi.security import APIKeyCookie, APIKeyHeader
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import security as tokens
from app.auth import service
from app.config import get_settings
from app.db import get_session
from app.errors import ApiError
from app.mock.auth import (
    CSRF_HEADER,
    CSRF_TOKEN,
    SESSION_COOKIE,
    has_permission,
    role_from_cookie,
)
from app.mock.errors import forced_error
from app.models import User
from app.schemas.common import ErrorResponse, Role

cookie_scheme = APIKeyCookie(name=SESSION_COOKIE, auto_error=False, scheme_name="SessionCookie")
csrf_scheme = APIKeyHeader(name=CSRF_HEADER, auto_error=False, scheme_name="CsrfToken")

WRITES = {"POST", "PUT", "PATCH", "DELETE"}
PUBLIC = None
Perm = str | tuple[str, ...] | None


class Principal(NamedTuple):
    role: Role
    user_id: UUID | None = None  # real sessions only; the mock has no user rows
    session_id: UUID | None = None


def principal(request: Request) -> Principal:
    p: Principal = request.state.principal
    return p


def current_user(request: Request) -> User:
    user: User = request.state.user
    return user


def _needed(perm: Perm) -> tuple[str, ...]:
    return () if perm is None else ((perm,) if isinstance(perm, str) else perm)


def _real_guard(
    perm: Perm, csrf: bool, during_password_change: bool
) -> Callable[..., Awaitable[Principal | None]]:
    """Session cookie, then CSRF for writes, then the forced password change, then the permission
    (docs/API.md order)."""
    needed = _needed(perm)

    async def dependency(
        request: Request,
        db: Annotated[AsyncSession, Depends(get_session)],
        session: Annotated[str | None, Security(cookie_scheme)] = None,
        csrf_token: Annotated[str | None, Security(csrf_scheme)] = None,
    ) -> Principal | None:
        if perm is None:
            return None
        found = await service.find_session(db, session) if session else None
        if found is None:
            raise ApiError(401, "unauthenticated", "Sign in again")
        row, user = found
        key = get_settings().session_key
        if csrf and not (csrf_token and tokens.same(tokens.digest(key, csrf_token), row.csrf_hash)):
            raise ApiError(403, "csrf_failed", "Missing or wrong CSRF token")
        if user.must_change_password and not during_password_change:
            raise ApiError(403, "password_change_required", "Change your temporary password first")
        role: Role = user.role
        for p in needed:
            if not has_permission(role, p):
                raise ApiError(403, "forbidden_role", "Your role cannot do this", {"permission": p})
        now = service.utcnow()
        if now - row.last_seen_at > service.LAST_SEEN_EVERY:
            await db.execute(
                update(type(row)).where(type(row).id == row.id).values(last_seen_at=now)
            )
            await db.commit()
        request.state.user = user
        who = Principal(role, user.id, row.id)
        request.state.principal = who
        return who

    return dependency


def _guard(perm: Perm, csrf: bool) -> Callable[..., Principal | None]:
    needed = _needed(perm)

    def dependency(
        request: Request,
        session: Annotated[str | None, Security(cookie_scheme)] = None,
        csrf_token: Annotated[str | None, Security(csrf_scheme)] = None,
        x_mock_error: Annotated[
            str | None,
            Header(
                description=(
                    "Mock API only: answer with this documented error code "
                    "(for example `version_conflict`)."
                )
            ),
        ] = None,
    ) -> Principal | None:
        if x_mock_error:
            err = forced_error(x_mock_error)
            if err is not None:
                raise err
        if perm is None:
            return None
        role = role_from_cookie(session)
        if role is None:
            raise ApiError(401, "unauthenticated", "Sign in again")
        if csrf and csrf_token != CSRF_TOKEN:
            raise ApiError(403, "csrf_failed", "Missing or wrong CSRF token")
        for p in needed:
            if not has_permission(role, p):
                raise ApiError(403, "forbidden_role", "Your role cannot do this", {"permission": p})
        who = Principal(role)
        request.state.principal = who
        return who

    return dependency


_ERROR_TEXT = {
    400: "validation_failed",
    401: "unauthenticated",
    403: "csrf_failed, forbidden_role or password_change_required",
    404: "not_found",
    409: "version_conflict, invalid_transition, weights_missing, quotation_locked, bill_exists, "
    "owner_protected, in_use, not_checked or pdf_not_available",
    423: "account_locked",
    429: "rate_limited",
}


def endpoint(
    router: APIRouter,
    method: str,
    path: str,
    *,
    perm: Perm,
    status_code: int = 200,
    errors: Sequence[int] = (),
    csrf: bool | None = None,
    real: bool = False,
    during_password_change: bool = False,
    conditional: Sequence[str] = (),
    **kwargs: Any,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register one route. `perm` is a permission name from docs/SECURITY.md, a tuple of names that
    are all required, `"any"` for any signed-in user, or `PUBLIC`. `real=True` checks a database
    session (A2) and refuses a user who must change the temporary password, unless the route sets
    `during_password_change`; otherwise the mock session of A0 is used."""
    needs_csrf = (method in WRITES and perm is not None) if csrf is None else csrf
    statuses = {400, 404, *errors} | ({401, 403} if perm is not None else set())
    responses: dict[int | str, dict[str, Any]] = {
        s: {"model": ErrorResponse, "description": _ERROR_TEXT[s]} for s in sorted(statuses)
    }
    responses.update(kwargs.pop("responses", {}))
    extra: dict[str, Any] = {
        "x-permission": "public"
        if perm is None
        else (perm if isinstance(perm, str) else list(perm))
    }
    if conditional:
        extra["x-permission-conditional"] = list(conditional)
    if status_code == 204:
        kwargs["response_class"] = Response
    guard = (
        _real_guard(perm, needs_csrf, during_password_change) if real else _guard(perm, needs_csrf)
    )
    return router.api_route(
        path,
        methods=[method],
        dependencies=[Depends(guard)],
        status_code=status_code,
        responses=responses,
        openapi_extra=extra,
        **kwargs,
    )
