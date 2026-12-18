from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.common import (
    BillStatus,
    Grams,
    LengthOption,
    Millimetres,
    Out,
    PageMeta,
    Paise,
    PricingBasis,
    Quantity,
    Ref,
    Schema,
    SellingUnit,
    SignedPaise,
    UtcDateTime,
    check_quantity,
)
from app.schemas.quotations import (
    MAX_LINES,
    CustomerIn,
    CustomerSnapshot,
    ItemStatus,
    Money,
    Required,
    Weight,
    Words,
    _ServerValuesDropped,
)


class BillLineIn(_ServerValuesDropped):
    """One bill line as typed by staff: inputs only. Amounts are computed by the server."""

    id: UUID
    product_id: UUID | None = None
    variant_id: UUID | None = None
    description: Required = Field(min_length=1, max_length=500)
    unit: SellingUnit
    quantity: Quantity
    length_option: LengthOption | None = None
    sheet_width_mm: int | None = None
    sheet_length_mm: int | None = None
    thickness_mm: Millimetres | None = None
    pricing_basis: PricingBasis
    rate_paise: Money
    actual_grams: Weight | None = Field(
        default=None, description="Weighed on the day (per-kg lines)"
    )
    note: Words | None = Field(default=None, max_length=500)

    @classmethod
    def server_values(cls) -> tuple[str, ...]:
        return ("amount_paise", "position", "size_label", "item_status")

    @model_validator(mode="after")
    def _quantity_fits_the_unit(self) -> Self:
        check_quantity(self.unit, self.quantity)
        return self


class BillLine(Out):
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
    actual_grams: Grams | None
    amount_paise: Paise
    note: str | None
    item_status: ItemStatus = "approved"


class BillIn(_ServerValuesDropped):
    version: int | None = Field(default=None, ge=1)
    customer: CustomerIn
    items: list[BillLineIn] = Field(max_length=MAX_LINES)
    discount_paise: Money = 0
    round_off: bool = False

    @classmethod
    def server_values(cls) -> tuple[str, ...]:
        return ("subtotal_paise", "total_paise", "round_off_paise")


class IssueBillRequest(Schema):
    version: int = Field(ge=1)
    checked: bool = Field(
        strict=True, description="The staff member confirmed the items were checked"
    )


class CancelBillRequest(Schema):
    reason: Required = Field(min_length=1, max_length=500)


class Bill(Out):
    id: UUID
    quotation_id: UUID | None
    quotation_number: str | None
    number: str | None
    status: BillStatus
    version: int
    customer: CustomerSnapshot
    items: list[BillLine]
    subtotal_paise: Paise
    discount_paise: Paise
    round_off_paise: SignedPaise
    total_paise: Paise
    checked_confirmed: bool
    created_by: Ref
    created_at: UtcDateTime
    issued_at: UtcDateTime | None
    issued_by: Ref | None
    cancelled_at: UtcDateTime | None
    cancel_reason: str | None
    has_pdf: bool


class BillSummary(Out):
    id: UUID
    number: str | None
    quotation_number: str | None
    status: BillStatus
    source: Literal["quotation", "direct"]
    customer_name: str
    customer_phone: str
    customer_town: str
    total_paise: Paise
    created_at: UtcDateTime
    issued_at: UtcDateTime | None


class BillPage(PageMeta):
    items: list[BillSummary]


class CompanySnapshot(Out):
    name: str
    phone: str
    address: tuple[str, str]
    email: str
    # What the owner chose to print when the bill was issued (D60); old snapshots print everything.
    show_name: bool = True
    show_address: bool = True
    show_phone: bool = True
    show_email: bool = True


class BillSnapshot(Out):
    """Everything an issued bill prints, frozen at issue. Stored as `bills.snapshot`."""

    company: CompanySnapshot
    number: str
    issued_at: UtcDateTime
    quotation_number: str | None
    customer: CustomerSnapshot
    items: list[BillLine]
    subtotal_paise: Paise
    discount_paise: Paise
    round_off_paise: SignedPaise
    total_paise: Paise
