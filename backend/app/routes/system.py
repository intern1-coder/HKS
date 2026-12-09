"""Health, sign-in, profile and dashboard."""

from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response

from app.config import get_settings
from app.errors import ApiError
from app.mock import data
from app.mock.auth import CSRF_TOKEN, SESSION_COOKIE, cookie_value, me, role_from_email
from app.routes.deps import PUBLIC, endpoint, principal
from app.schemas.auth import ChangePasswordRequest, LoginRequest, LoginResponse, Me
from app.schemas.common import Health
from app.schemas.misc import DashboardCounts

health_router = APIRouter(tags=["system"])
router = APIRouter()


@health_router.get(
    "/health",
    response_model=Health,
    operation_id="health",
    openapi_extra={"x-permission": "public"},
)
async def health() -> Health:
    """Liveness check: no database call. Used by Docker Compose, CI and the connection monitor."""
    return Health(ok=True, time=datetime.now(UTC))


@endpoint(
    router,
    "POST",
    "/auth/login",
    perm=PUBLIC,
    tags=["auth"],
    errors=(401, 423),
    response_model=LoginResponse,
    operation_id="login",
)
async def login(body: LoginRequest, response: Response) -> LoginResponse:
    """Start a session: sets the HTTP-only session cookie and returns the CSRF token.

    Mock users: `owner@example.test`, `sales@example.test`, `office@example.test`,
    `accountant@example.test` with any non-empty password. A wrong email gives the same 401 as a
    wrong password.
    """
    role = role_from_email(body.email)
    if role is None or not body.password:
        raise ApiError(401, "unauthenticated", "Wrong email or password")
    response.set_cookie(
        SESSION_COOKIE,
        cookie_value(role),
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
        path="/",
    )
    return LoginResponse(csrf_token=CSRF_TOKEN, user=me(role))


@endpoint(
    router,
    "POST",
    "/auth/logout",
    perm="any",
    status_code=204,
    tags=["auth"],
    operation_id="logout",
)
async def logout(response: Response) -> Response:
    """End the session and clear the cookie."""
    out = Response(status_code=204)
    out.delete_cookie(SESSION_COOKIE, path="/")
    return out


@endpoint(
    router,
    "POST",
    "/auth/change-password",
    perm="any",
    status_code=204,
    errors=(423,),
    tags=["auth"],
    operation_id="change_password",
)
async def change_password(body: ChangePasswordRequest) -> Response:
    """Change your own password (mock: nothing is stored; use `X-Mock-Error` for error states)."""
    return Response(status_code=204)


@endpoint(router, "GET", "/me", perm="any", tags=["auth"], response_model=Me, operation_id="get_me")
async def get_me(request: Request) -> Me:
    """Profile and permission list of the signed-in user."""
    return me(principal(request).role)


@endpoint(
    router,
    "GET",
    "/dashboard",
    perm="quotations.view",
    tags=["dashboard"],
    response_model=DashboardCounts,
    operation_id="get_dashboard",
)
async def get_dashboard() -> DashboardCounts:
    """Counts for the Home screen."""
    return data.DASHBOARD
