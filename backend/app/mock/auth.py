"""Mock sessions for the A0 contract (placeholder; the real login, sessions and permission
catalogue arrive in A2). Conventions match docs/API.md and docs/SECURITY.md."""

from uuid import UUID, uuid5

from app.schemas.auth import Me
from app.schemas.common import Role

SESSION_COOKIE = "lakshmi_session"
CSRF_HEADER = "X-CSRF-Token"
CSRF_TOKEN = "mock-csrf-token"  # noqa: S105 (a fixed value for placeholder data, not a secret)
MOCK_NS = UUID("6f1c0c1e-7c53-4f0e-9d0d-5a1d1c0a4a01")

ROLES: tuple[Role, ...] = ("owner", "sales", "office", "accountant")

# Permission table of docs/SECURITY.md.
PERMISSIONS: dict[str, set[Role]] = {
    "quotations.view": {"owner", "sales", "office", "accountant"},
    "quotations.edit": {"owner", "sales", "office"},
    "quotations.approve": {"owner", "sales", "office"},
    "quotations.cancel_approved": {"owner"},
    "bills.issue": {"owner", "sales", "office"},
    "bills.cancel": {"owner"},
    "catalog.edit": {"owner", "office"},
    "enquiries.manage": {"owner", "sales", "office"},
    "exports.view": {"owner", "office", "accountant"},
    "reports.view": {"owner", "accountant"},
    "settings.edit": {"owner"},
    "users.manage": {"owner"},
}
ANY_STAFF = "any"

_NAMES: dict[Role, str] = {
    "owner": "Sample Owner",
    "sales": "Sample Sales",
    "office": "Sample Office",
    "accountant": "Sample Accountant",
}


def user_id(role: Role) -> UUID:
    return uuid5(MOCK_NS, f"user:{role}")


def has_permission(role: Role, permission: str) -> bool:
    return permission == ANY_STAFF or role in PERMISSIONS[permission]


def me(role: Role) -> Me:
    return Me(
        id=user_id(role),
        email=f"{role}@example.test",
        full_name=_NAMES[role],
        phone="+919876500100",
        role=role,
        permissions=sorted(p for p, roles in PERMISSIONS.items() if role in roles),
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
