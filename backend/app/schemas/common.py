"""Shared types for the API contract (docs/API.md).

Money is whole paise and weight is whole grams (integers). Quantities and millimetre dimensions
travel as decimal strings so no float is ever sent: "12.345" kg, "1.2" mm.
"""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

Role = Literal["owner", "office", "sales", "accountant"]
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
    "not_checked",
    "pdf_not_available",
    "rate_limited",
]

# "12", "12.3", "12.345": at most 3 decimals (weights in kg.gm, counts, sqft/rft/job quantities).
Quantity = Annotated[str, StringConstraints(pattern=r"^\d{1,9}(\.\d{1,3})?$")]
# Millimetres with up to 2 decimals, e.g. a 1.2 mm sheet.
Millimetres = Annotated[str, StringConstraints(pattern=r"^\d{1,5}(\.\d{1,2})?$")]
Paise = Annotated[int, Field(ge=0, description="Whole paise (100 paise = 1 rupee)")]
SignedPaise = Annotated[int, Field(description="Whole paise; may be negative (round off)")]
Grams = Annotated[int, Field(ge=0, description="Whole grams")]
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
