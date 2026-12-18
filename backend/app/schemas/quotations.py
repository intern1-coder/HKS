from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, BeforeValidator, Field, model_validator

from app.domain.quotation import normalise_phone
from app.schemas.catalog import Edited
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


def _storable(value: str) -> str:
    if "\x00" in value:
        raise ValueError("must not contain a NUL character")
    return value


def _filled(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return _storable(value).strip()


def _mobile(value: object) -> object:
    return normalise_phone(value) if isinstance(value, str) else value


Words = Annotated[str, AfterValidator(_storable)]
Required = Annotated[str, AfterValidator(_filled)]
Mobile = Annotated[Phone, BeforeValidator(_mobile)]
# Strict: money and weights are whole numbers in JSON, never "850" or 850.0.
Money = Annotated[Paise, Field(strict=True)]
Weight = Annotated[Grams, Field(strict=True)]
SheetMm = Annotated[int, Field(strict=True, ge=1, le=100_000)]
MAX_LINES = 200


class _ServerValuesDropped(Schema):
    """Totals and amounts are the server's: if a client sends them back they are ignored."""

    @model_validator(mode="before")
    @classmethod
    def _drop(cls, data: Any) -> Any:
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if k not in cls.server_values()}
        return data

    @classmethod
    def server_values(cls) -> tuple[str, ...]:
        return ()


class CustomerIn(Schema):
    name: Required = Field(min_length=1, max_length=120)
    phone: Mobile
    town: Required = Field(min_length=1, max_length=80)
    address: Words | None = Field(default=None, max_length=500)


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


ItemStatus = Literal["approved", "pending"]


class LineIn(_ServerValuesDropped):
    """One quotation line as typed by staff: inputs only. Amounts are computed by the server.

    With `variant_id` the sizes may be left out: they are filled from the catalog, and a value that
    differs from the catalog is refused.
    """

    id: UUID = Field(description="Client-generated; makes retried saves idempotent")
    product_id: UUID | None = None
    variant_id: UUID | None = None
    description: Required = Field(min_length=1, max_length=500)
    unit: SellingUnit
    quantity: Quantity
    length_option: LengthOption | None = None
    sheet_width_mm: SheetMm | None = None
    sheet_length_mm: SheetMm | None = None
    thickness_mm: Millimetres | None = None
    pricing_basis: PricingBasis
    rate_paise: Money = Field(description="0 means not priced yet; such a line cannot be confirmed")
    estimated_grams: Weight | None = None
    note: Words | None = Field(default=None, max_length=500)

    @classmethod
    def server_values(cls) -> tuple[str, ...]:
        return ("amount_paise", "is_estimate", "position", "size_label", "item_status")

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
    size_label: str | None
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
    item_status: ItemStatus = Field(
        default="approved", description="pending: added by staff, not yet in the catalogue (star)"
    )


class QuotationIn(_ServerValuesDropped):
    version: int | None = Field(
        default=None, ge=1, description="Version the client started from; omit when creating"
    )
    customer: CustomerIn
    items: list[LineIn] = Field(max_length=MAX_LINES)
    discount_paise: Money = 0
    round_off: bool = False
    notes: Words | None = Field(default=None, max_length=500)
    internal_notes: Words | None = Field(default=None, max_length=2000)
    client_created_at: UtcDateTime | None = Field(
        default=None, description="Device time of an offline-created draft; display only"
    )

    @classmethod
    def server_values(cls) -> tuple[str, ...]:
        return ("subtotal_paise", "total_paise", "round_off_paise", "has_estimates")


class LockRequest(Schema):
    locked: bool = Field(strict=True, description="true to refuse edits, false to allow them")


class CancelRequest(Schema):
    reason: Words | None = Field(default=None, max_length=500)


class Quotation(Edited):
    id: UUID
    number: str | None
    revision: int
    version: int
    status: QuotationStatus
    locked: bool = Field(
        description="True while a save with changes would be refused with `quotation_locked`"
    )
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


class QuotationSummary(Edited):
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
    approved_at: UtcDateTime | None
    bill_number: str | None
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
    "locked",
    "unlocked",
]


class QuotationEvent(Out):
    id: UUID
    type: QuotationEventType
    actor: Ref | None
    created_at: UtcDateTime
    payload: dict[str, Any]
