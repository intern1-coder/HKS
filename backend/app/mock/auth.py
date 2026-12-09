"""Mock sessions for the A0 contract (MOCK_API=true). The permission catalogue is the real one in
app/domain/permissions.py; the real login, sessions and users are in app/auth and app/routes."""

from uuid import UUID, uuid5

from app.domain.permissions import PERMISSIONS as PERMISSIONS
from app.domain.permissions import ROLES as ROLES
from app.domain.permissions import has_permission as has_permission
from app.domain.permissions import permissions_for
from app.schemas.auth import Me
from app.schemas.common import Role

SESSION_COOKIE = "lakshmi_session"
CSRF_HEADER = "X-CSRF-Token"
CSRF_TOKEN = "mock-csrf-token"  # noqa: S105 (a fixed value for placeholder data, not a secret)
MOCK_NS = UUID("6f1c0c1e-7c53-4f0e-9d0d-5a1d1c0a4a01")

_NAMES: dict[Role, str] = {
    "owner": "Sample Owner",
    "sales": "Sample Sales",
    "office": "Sample Office",
    "accountant": "Sample Accountant",
}


def user_id(role: Role) -> UUID:
    return uuid5(MOCK_NS, f"user:{role}")


def me(role: Role) -> Me:
    return Me(
        id=user_id(role),
        email=f"{role}@example.test",
        full_name=_NAMES[role],
        phone="+919876500100",
        role=role,
        permissions=permissions_for(role),
        must_change_password=False,
    )


def role_from_email(email: str) -> Role | None:
    for role in ROLES:
        if email.strip().lower() == f"{role}@example.test":
            return role
    return None


def role_from_cookie(value: str | None) -> Role | None:
    if value and value.startswith("mock-"):
        for role in ROLES:
            if value == f"mock-{role}":
                return role
    return None


def cookie_value(role: Role) -> str:
    return f"mock-{role}"
