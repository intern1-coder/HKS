from typing import Any, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import (
    Grams,
    LengthOption,
    Millimetres,
    Out,
    PageMeta,
    Paise,
    Phone,
    PricingBasis,
    Quantity,
    QuotationStatus,
    Ref,
    Schema,
    SellingUnit,
    SignedPaise,
    UtcDateTime,
    check_quantity,
)


class CustomerIn(Schema):
    name: str = Field(min_length=1, max_length=120)
    phone: Phone
    town: str = Field(min_length=1, max_length=80)
    address: str | None = None


class CustomerSnapshot(Out):
    """Customer as it was when the document was saved."""

    customer_id: UUID | None
    name: str
    phone: str
    town: str
    address: str | None


class Customer(Out):
    id: UUID
    name: str
    phone: str
    town: str
    address: str | None
    notes: str | None


class LineIn(Schema):
    """One quotation line as typed by staff: inputs only. Amounts are computed by the server."""

    id: UUID = Field(description="Client-generated; makes retried saves idempotent")
    product_id: UUID | None = None
    variant_id: UUID | None = None
    description: str = Field(min_length=1)
    unit: SellingUnit
    quantity: Quantity
    length_option: LengthOption | None = None
    sheet_width_mm: int | None = None
    sheet_length_mm: int | None = None
    thickness_mm: Millimetres | None = None
    pricing_basis: PricingBasis
    rate_paise: Paise
    estimated_grams: Grams | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _quantity_fits_the_unit(self) -> Self:
        check_quantity(self.unit, self.quantity)
        return self


class Line(Out):
    id: UUID
    position: int
    product_id: UUID | None
    variant_id: UUID | None
    description: str
    unit: SellingUnit
    quantity: Quantity
    length_option: LengthOption | None
    sheet_width_mm: int | None
    sheet_length_mm: int | None
    thickness_mm: Millimetres | None
    pricing_basis: PricingBasis
    rate_paise: Paise
    estimated_grams: Grams | None
    amount_paise: Paise
    is_estimate: bool
    note: str | None


class QuotationIn(Schema):
    version: int | None = Field(
        default=None, ge=1, description="Version the client started from; omit when creating"
    )
    customer: CustomerIn
    items: list[LineIn]
    discount_paise: Paise = 0
    round_off: bool = False
    notes: str | None = None
    internal_notes: str | None = None
    client_created_at: UtcDateTime | None = Field(
        default=None, description="Device time of an offline-created draft; display only"
    )


class CancelRequest(Schema):
    reason: str | None = None


class Quotation(Out):
    id: UUID
    number: str | None
    revision: int
    version: int
    status: QuotationStatus
    customer: CustomerSnapshot
    salesperson: Ref
    items: list[Line]
    subtotal_paise: Paise
    discount_paise: Paise
    round_off_paise: SignedPaise
    total_paise: Paise
    has_estimates: bool
    notes: str | None
    internal_notes: str | None
    enquiry_id: UUID | None
    quoted_at: UtcDateTime
    confirmed_at: UtcDateTime | None
    approved_at: UtcDateTime | None
    approved_by: Ref | None
    billed_at: UtcDateTime | None
    cancelled_at: UtcDateTime | None
    expires_in_days: int | None = Field(description="Days left before the 15-day auto-delete")
    bill_id: UUID | None
    can_make_bill: bool


class QuotationSummary(Out):
    id: UUID
    number: str | None
    status: QuotationStatus
    customer_name: str
    customer_phone: str
    customer_town: str
    total_paise: Paise
    has_estimates: bool
    salesperson_name: str
    quoted_at: UtcDateTime
    expires_in_days: int | None


class QuotationPage(PageMeta):
    items: list[QuotationSummary]


QuotationEventType = Literal[
    "created",
    "edited",
    "confirmed",
    "approved",
    "revised",
    "billed",
    "bill_cancelled",
    "cancelled",
    "pdf_generated",
]


class QuotationEvent(Out):
    id: UUID
    type: QuotationEventType
    actor: Ref | None
    created_at: UtcDateTime
    payload: dict[str, Any]
