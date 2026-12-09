"""Shared route plumbing: authentication, CSRF, permission checks and documented errors.

Order of checks (docs/API.md): session, then CSRF for writes, then the route's permission, and only
then the body is validated, so a forbidden role never learns about field errors.
"""

from collections.abc import Callable, Sequence
from typing import Annotated, Any, NamedTuple

from fastapi import APIRouter, Depends, Header, Request, Response, Security
from fastapi.security import APIKeyCookie, APIKeyHeader

from app.errors import ApiError
from app.mock.auth import (
    CSRF_HEADER,
    CSRF_TOKEN,
    SESSION_COOKIE,
    has_permission,
    role_from_cookie,
)
from app.mock.errors import forced_error
from app.schemas.common import ErrorResponse, Role

cookie_scheme = APIKeyCookie(name=SESSION_COOKIE, auto_error=False, scheme_name="SessionCookie")
csrf_scheme = APIKeyHeader(name=CSRF_HEADER, auto_error=False, scheme_name="CsrfToken")

WRITES = {"POST", "PUT", "PATCH", "DELETE"}
PUBLIC = None
Perm = str | tuple[str, ...] | None


class Principal(NamedTuple):
    role: Role


def principal(request: Request) -> Principal:
    p: Principal = request.state.principal
    return p


def _guard(perm: Perm, csrf: bool) -> Callable[..., Principal | None]:
    needed: tuple[str, ...] = () if perm is None else ((perm,) if isinstance(perm, str) else perm)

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
    403: "csrf_failed or forbidden_role",
    404: "not_found",
    409: "version_conflict, invalid_transition, weights_missing, quotation_locked, bill_exists, "
    "not_checked or pdf_not_available",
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
    conditional: Sequence[str] = (),
    **kwargs: Any,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Register one route. `perm` is a permission name from docs/SECURITY.md, a tuple of names that
    are all required, `"any"` for any signed-in user, or `PUBLIC`."""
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
    return router.api_route(
        path,
        methods=[method],
        dependencies=[Depends(_guard(perm, needs_csrf))],
        status_code=status_code,
        responses=responses,
        openapi_extra=extra,
        **kwargs,
    )
