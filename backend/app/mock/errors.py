"""Forced errors for the mock API: send `X-Mock-Error: <code>` and any route answers with that
documented error, so the front ends can build and test every error state (docs/API.md)."""

from datetime import timedelta

from app.errors import ApiError
from app.mock import data
from app.schemas.common import ErrorCode


def forced_error(code: str) -> ApiError | None:
    q = data.Q_CONFIRMED
    table: dict[str, ApiError] = {
        "validation_failed": ApiError(
            400,
            "validation_failed",
            "The request is not valid",
            {
                "fields": [
                    {"field": "customer.phone", "message": "Not a valid Indian mobile number"}
                ]
            },
        ),
        "unauthenticated": ApiError(401, "unauthenticated", "Sign in again"),
        "csrf_failed": ApiError(403, "csrf_failed", "Missing or wrong CSRF token"),
        "forbidden_role": ApiError(
            403,
            "forbidden_role",
            "Your role cannot do this",
            {"permission": "quotations.edit"},
        ),
        "not_found": ApiError(404, "not_found", "Not found"),
        "account_locked": ApiError(
            423,
            "account_locked",
            "Too many failed sign-ins; try again in 15 minutes",
            {"locked_until": (data.ts(7, 12) + timedelta(minutes=15)).isoformat()},
        ),
        "version_conflict": ApiError(
            409,
            "version_conflict",
            "Quotation changed on another device",
            {"server": q.model_dump(mode="json")},
        ),
        "invalid_transition": ApiError(
            409,
            "invalid_transition",
            "That status change is not allowed",
            {"from": "draft", "to": "approved"},
        ),
        "weights_missing": ApiError(
            409,
            "weights_missing",
            "Weigh every per-kg line before issuing",
            {"item_ids": [str(data.B_UNWEIGHED.items[1].id)]},
        ),
        "quotation_locked": ApiError(
            409, "quotation_locked", "This quotation has a bill and cannot be changed"
        ),
        "bill_exists": ApiError(
            409,
            "bill_exists",
            "This quotation already has a bill",
            {"bill_id": str(data.B_ISSUED.id)},
        ),
        "owner_protected": ApiError(
            409,
            "owner_protected",
            "There must always be one active owner",
            {"reason": "last_owner"},
        ),
        "in_use": ApiError(
            409,
            "in_use",
            "This category still has products or sub-categories",
            {"products": 1, "children": 0},
        ),
        "password_change_required": ApiError(
            403, "password_change_required", "Change your temporary password first"
        ),
        "not_checked": ApiError(409, "not_checked", "Confirm the items were checked"),
        "pdf_not_available": ApiError(
            409, "pdf_not_available", "The PDF is not available for this status"
        ),
        "rate_limited": ApiError(
            429, "rate_limited", "Too many requests", {"retry_after_seconds": 3600}
        ),
    }
    return table.get(code)


ALL_CODES: tuple[ErrorCode, ...] = (
    "validation_failed",
    "unauthenticated",
    "csrf_failed",
    "forbidden_role",
    "account_locked",
    "not_found",
    "version_conflict",
    "invalid_transition",
    "weights_missing",
    "quotation_locked",
    "bill_exists",
    "owner_protected",
    "in_use",
    "password_change_required",
    "not_checked",
    "pdf_not_available",
    "rate_limited",
)
