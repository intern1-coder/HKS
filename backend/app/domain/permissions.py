"""The permission catalogue (docs/SECURITY.md is the source; tests/unit compares the two).

Every route names exactly one of these permissions, or `ANY_STAFF` for any signed-in user.
"""

from typing import Literal

Role = Literal["owner", "office", "sales", "accountant"]
ROLES: tuple[Role, ...] = ("owner", "sales", "office", "accountant")

ANY_STAFF = "any"

PERMISSIONS: dict[str, frozenset[Role]] = {
    "quotations.view": frozenset({"owner", "sales", "office", "accountant"}),
    "quotations.edit": frozenset({"owner", "sales", "office"}),
    "quotations.approve": frozenset({"owner", "sales", "office"}),
    "quotations.cancel_approved": frozenset({"owner"}),
    "bills.issue": frozenset({"owner", "sales", "office"}),
    "bills.cancel": frozenset({"owner"}),
    "catalog.edit": frozenset({"owner", "office"}),
    "enquiries.manage": frozenset({"owner", "sales", "office"}),
    "exports.view": frozenset({"owner", "office", "accountant"}),
    "reports.view": frozenset({"owner", "accountant"}),
    "settings.edit": frozenset({"owner"}),
    "items.approve": frozenset({"owner"}),
    "users.manage": frozenset({"owner"}),
}


def has_permission(role: Role, permission: str) -> bool:
    return permission == ANY_STAFF or role in PERMISSIONS[permission]


def permissions_for(role: Role) -> list[str]:
    return sorted(p for p, roles in PERMISSIONS.items() if role in roles)
