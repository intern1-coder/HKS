"""Shared types for the API contract (docs/API.md).

Money is whole paise and weight is whole grams (integers). Quantities and millimetre dimensions
travel as decimal strings so no float is ever sent: "12.345" kg, "1.2" mm.
"""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from app.domain.permissions import Role as Role

SellingUnit = Literal["pcs", "sheet", "length", "kg", "sqft", "rft", "job"]
PricingBasis = Literal["per_unit", "per_kg"]
LengthOption = Literal["12ft", "20ft"]
QuotationStatus = Literal["draft", "confirmed", "approved", "billed", "cancelled"]
BillStatus = Literal["draft", "issued", "cancelled"]
EnquiryStatus = Literal["new", "contacted", "converted", "closed"]
ErrorCode = Literal[
    "validation_failed",
    "unauthenticated",
    "csrf_failed",
    "account_locked",
    "forbidden_role",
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
]

# "12", "12.3", "12.345": at most 3 decimals (weights in kg.gm, counts, sqft/rft/job quantities).
Quantity = Annotated[str, StringConstraints(pattern=r"^\d{1,9}(\.\d{1,3})?$")]
# Millimetres with up to 2 decimals, e.g. a 1.2 mm sheet.
Millimetres = Annotated[str, StringConstraints(pattern=r"^\d{1,5}(\.\d{1,2})?$")]
MAX_PAISE = 10**12  # 10^10 rupees: far above any bill, and safe as a JavaScript number
MAX_GRAMS = 10**9
Paise = Annotated[int, Field(ge=0, le=MAX_PAISE, description="Whole paise (100 paise = 1 rupee)")]
SignedPaise = Annotated[
    int,
    Field(ge=-MAX_PAISE, le=MAX_PAISE, description="Whole paise; may be negative (round off)"),
]
Grams = Annotated[int, Field(ge=0, le=MAX_GRAMS, description="Whole grams")]
Phone = Annotated[str, StringConstraints(pattern=r"^\+91[6-9]\d{9}$")]

UtcDateTime = AwareDatetime


class Schema(BaseModel):
    """Base for request bodies: unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")


class Out(BaseModel):
    """Base for responses."""

    model_config = ConfigDict(extra="forbid")


class ErrorBody(Out):
    code: ErrorCode
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(Out):
    error: ErrorBody


class PageMeta(Out):
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total: int = Field(ge=0)


class Ref(Out):
    id: UUID
    name: str


class Health(Out):
    ok: bool
    time: datetime


WHOLE_UNITS = ("pcs", "sheet", "length")


def check_quantity(unit: str, quantity: str) -> str:
    """pcs, sheet and length are whole numbers of at least 1; the others are above zero
    (docs/BUSINESS_RULES.md section 1)."""
    if unit in WHOLE_UNITS and (not quantity.isdigit() or int(quantity) < 1):
        raise ValueError(f"{unit} needs a whole number of at least 1")
    if float(quantity) <= 0:
        raise ValueError("quantity must be above zero")
    return quantity
