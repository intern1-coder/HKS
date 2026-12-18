from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import Field, StrictInt, StringConstraints

from app.schemas.bills import BillSummary
from app.schemas.common import (
    EnquiryStatus,
    Out,
    PageMeta,
    Paise,
    Phone,
    Role,
    Schema,
    UtcDateTime,
)
from app.schemas.quotations import Customer, QuotationSummary


class CustomerDetail(Customer):
    quotations: list[QuotationSummary]
    bills: list[BillSummary]


class CustomerPage(PageMeta):
    items: list[Customer]


class DashboardCounts(Out):
    drafts: int
    confirmed: int
    approved_to_bill: int
    bill_drafts: int
    new_enquiries: int
    expiring_soon: int


# ---- enquiries ----------------------------------------------------------------------------
class EnquiryItemIn(Schema):
    product_slug: str | None = None
    text: str = Field(min_length=1, max_length=200)
    quantity_note: str | None = Field(default=None, max_length=100)


class EnquiryIn(Schema):
    """Website request-a-quote form."""

    name: str = Field(min_length=1, max_length=120)
    phone: Phone
    town: str = Field(min_length=1, max_length=80)
    email: str | None = None
    message: str | None = Field(default=None, max_length=2000)
    items: list[EnquiryItemIn] = Field(default_factory=list)
    turnstile_token: str = Field(min_length=1)


class EnquiryAccepted(Out):
    id: UUID


class EnquiryItem(Out):
    id: UUID
    product_id: UUID | None
    text: str
    quantity_note: str | None


class Enquiry(Out):
    id: UUID
    name: str
    phone: str
    town: str
    email: str | None
    message: str | None
    status: EnquiryStatus
    assigned_to: UUID | None
    staff_notes: str | None
    quotation_id: UUID | None
    read_at: UtcDateTime | None
    created_at: UtcDateTime
    items: list[EnquiryItem]


class EnquiryPage(PageMeta):
    items: list[Enquiry]


class EnquiryPatch(Schema):
    status: EnquiryStatus | None = None
    staff_notes: str | None = None
    read: bool | None = Field(default=None, description="true marks it read")


class ConvertedEnquiry(Out):
    quotation_id: UUID


# ---- users, settings, push ----------------------------------------------------------------
class User(Out):
    id: UUID
    email: str
    full_name: str
    phone: str | None
    role: Role
    is_active: bool
    last_login_at: UtcDateTime | None
    must_change_password: bool


# Whitespace is stripped before the length check, so a blank name is a 400 naming `full_name`.
PersonName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class UserCreate(Schema):
    email: str
    full_name: PersonName
    phone: str | None = None
    role: Role
    temporary_password: str = Field(
        min_length=12, max_length=256, description="Changed at first login"
    )


class UserPatch(Schema):
    full_name: PersonName | None = None
    phone: str | None = None
    role: Role | None = None
    is_active: bool | None = None
    reset_password: str | None = Field(default=None, min_length=12, max_length=256)


class Settings(Out):
    company_name: str
    address: str
    phones: list[str]
    quotation_terms: str
    bill_terms: str
    auto_delete_days: int = Field(description="Days before an unapproved quotation is deleted")
    show_company_name: bool = Field(description="Print the company name on PDFs")
    show_address: bool = Field(description="Print the company address on PDFs")
    show_phone: bool = Field(description="Print the company phone on PDFs")
    show_email: bool = Field(description="Print the company email on PDFs")
    logo_url: str | None


class SettingsPatch(Schema):
    company_name: str | None = Field(default=None, min_length=1)
    address: str | None = None
    phones: list[str] | None = None
    quotation_terms: str | None = None
    bill_terms: str | None = None
    auto_delete_days: StrictInt | None = Field(default=None, ge=1, le=365)
    show_company_name: bool | None = None
    show_address: bool | None = None
    show_phone: bool | None = None
    show_email: bool | None = None


class PushSubscriptionIn(Schema):
    endpoint: str = Field(min_length=1)
    p256dh: str = Field(min_length=1)
    auth: str = Field(min_length=1)
    device_label: str | None = None


class PushSubscription(Out):
    id: UUID
    endpoint: str
    device_label: str | None


# ---- reports (FR-95 to FR-99) --------------------------------------------------------------
class ReportRange(Out):
    from_date: date
    to_date: date
    preset: str | None


class SummaryPeriod(Out):
    period_start: date
    quotations_made: int
    bills_issued: int
    bills_total_paise: Paise


class SalespersonSummary(Out):
    salesperson: str
    quotations_made: int
    quotations_confirmed: int
    quotations_approved: int
    bills_issued: int
    bills_total_paise: Paise


class ReportSummary(Out):
    range: ReportRange
    quotations_made: int
    quotations_confirmed: int
    quotations_approved: int
    quotations_unapproved: int
    bills_issued: int
    bills_total_paise: Paise
    bills_from_quotation: int
    bills_direct: int
    bills_cancelled: int
    average_bill_paise: Paise
    by_salesperson: list[SalespersonSummary]
    by_period: list[SummaryPeriod]


class ItemQuantityRow(Out):
    product_id: UUID | None
    description: str
    unit: str
    quantity: str
    weight_grams: int | None
    amount_paise: Paise


class ReportItems(Out):
    range: ReportRange
    rows: list[ItemQuantityRow]
    total_amount_paise: Paise


class ReportBillRow(Out):
    bill_id: UUID
    number: str
    issued_at: UtcDateTime
    customer_name: str
    town: str
    salesperson: str
    source: str
    line_count: int
    total_paise: Paise


class ReportBills(PageMeta):
    range: ReportRange
    items: list[ReportBillRow]
    cancelled: list[ReportBillRow]


class UserPage(PageMeta):
    items: list[User]
