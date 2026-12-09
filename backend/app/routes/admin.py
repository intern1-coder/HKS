"""Enquiries, users, settings, push subscriptions, CSV export and owner reports."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.errors import ApiError
from app.mock import data
from app.mock.files import sample_csv, sample_pdf, sample_xlsx
from app.routes.deps import endpoint
from app.schemas.common import EnquiryStatus
from app.schemas.misc import (
    ConvertedEnquiry,
    Enquiry,
    EnquiryPage,
    EnquiryPatch,
    PushSubscription,
    PushSubscriptionIn,
    ReportBills,
    ReportItems,
    ReportSummary,
    Settings,
    SettingsPatch,
    User,
    UserCreate,
    UserPage,
    UserPatch,
)

router = APIRouter()
Preset = Annotated[
    Literal["this_week", "last_week", "this_month", "last_month"] | None,
    Query(description="Overrides from and to (IST; weeks Monday to Sunday)"),
]
From = Annotated[date | None, Query(alias="from")]
PDF = {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}
XLSX = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": {
        "schema": {"type": "string", "format": "binary"}
    }
}


# ---- enquiries -------------------------------------------------------------------------------
def _enquiry(enquiry_id: UUID) -> Enquiry:
    e = data.ENQUIRIES.get(enquiry_id)
    if e is None:
        raise ApiError(404, "not_found", "Enquiry not found")
    return e


@endpoint(
    router,
    "GET",
    "/enquiries",
    perm="enquiries.manage",
    tags=["enquiries"],
    response_model=EnquiryPage,
    operation_id="list_enquiries",
)
async def list_enquiries(
    status: EnquiryStatus | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> EnquiryPage:
    """Website enquiries inbox."""
    found = [e for e in data.ENQUIRIES.values() if status is None or e.status == status]
    items, total = data.page(found, page, page_size)
    return EnquiryPage(items=items, page=page, page_size=page_size, total=total)


@endpoint(
    router,
    "PATCH",
    "/enquiries/{enquiry_id}",
    perm="enquiries.manage",
    tags=["enquiries"],
    response_model=Enquiry,
    operation_id="update_enquiry",
)
async def update_enquiry(enquiry_id: UUID, body: EnquiryPatch) -> Enquiry:
    """Status, staff notes, mark read."""
    e = _enquiry(enquiry_id)
    update: dict[str, object] = body.model_dump(exclude_unset=True, exclude={"read"})
    if body.read:
        update["read_at"] = data.ts(7, 9)
    return e.model_copy(update=update)


@endpoint(
    router,
    "POST",
    "/enquiries/{enquiry_id}/convert",
    perm=("enquiries.manage", "quotations.edit"),
    tags=["enquiries"],
    errors=(409,),
    response_model=ConvertedEnquiry,
    operation_id="convert_enquiry",
)
async def convert_enquiry(enquiry_id: UUID) -> ConvertedEnquiry:
    """Turn an enquiry into a draft quotation."""
    e = _enquiry(enquiry_id)
    if e.status == "converted" and e.quotation_id is not None:
        raise ApiError(
            409,
            "invalid_transition",
            "This enquiry is already converted",
            {"from": e.status, "to": "converted"},
        )
    return ConvertedEnquiry(quotation_id=data.Q_DRAFT.id)


# ---- users -----------------------------------------------------------------------------------
@endpoint(
    router,
    "GET",
    "/users",
    perm="users.manage",
    tags=["users"],
    response_model=UserPage,
    operation_id="list_users",
)
async def list_users() -> UserPage:
    """All staff accounts."""
    return UserPage(items=data.USERS, page=1, page_size=len(data.USERS), total=len(data.USERS))


@endpoint(
    router,
    "POST",
    "/users",
    perm="users.manage",
    tags=["users"],
    status_code=201,
    response_model=User,
    operation_id="create_user",
)
async def create_user(body: UserCreate) -> User:
    """Create an account with a temporary password (changed at first login)."""
    return User(
        id=data.uid("user", body.email),
        email=body.email,
        full_name=body.full_name,
        phone=body.phone,
        role=body.role,
        is_active=True,
        last_login_at=None,
        must_change_password=True,
    )


@endpoint(
    router,
    "PATCH",
    "/users/{user_id}",
    perm="users.manage",
    tags=["users"],
    response_model=User,
    operation_id="update_user",
)
async def update_user(user_id: UUID, body: UserPatch) -> User:
    """Role, deactivate, reset password."""
    u = next((x for x in data.USERS if x.id == user_id), None)
    if u is None:
        raise ApiError(404, "not_found", "User not found")
    update: dict[str, object] = body.model_dump(exclude_unset=True, exclude={"reset_password"})
    if body.reset_password:
        update["must_change_password"] = True
    return u.model_copy(update=update)


# ---- settings, push --------------------------------------------------------------------------
@endpoint(
    router,
    "GET",
    "/settings",
    perm="any",
    tags=["settings"],
    response_model=Settings,
    operation_id="get_settings",
)
async def get_settings() -> Settings:
    """Company details and terms."""
    return data.SETTINGS


@endpoint(
    router,
    "PATCH",
    "/settings",
    perm="settings.edit",
    tags=["settings"],
    response_model=Settings,
    operation_id="update_settings",
)
async def update_settings(body: SettingsPatch) -> Settings:
    return data.SETTINGS.model_copy(update=body.model_dump(exclude_unset=True))


@endpoint(
    router,
    "POST",
    "/push/subscriptions",
    perm="any",
    tags=["push"],
    status_code=201,
    response_model=PushSubscription,
    operation_id="add_push_subscription",
)
async def add_push_subscription(body: PushSubscriptionIn) -> PushSubscription:
    """Register this device for Web Push."""
    return PushSubscription(
        id=data.uid("push", body.endpoint), endpoint=body.endpoint, device_label=body.device_label
    )


@endpoint(
    router,
    "DELETE",
    "/push/subscriptions",
    perm="any",
    tags=["push"],
    status_code=204,
    operation_id="remove_push_subscription",
)
async def remove_push_subscription(
    endpoint_url: Annotated[str, Query(alias="endpoint", min_length=1)],
) -> Response:
    """Remove this device's subscription."""
    return Response(status_code=204)


# ---- exports and reports ---------------------------------------------------------------------
@endpoint(
    router,
    "GET",
    "/exports/quotations.csv",
    perm="exports.view",
    tags=["exports"],
    response_class=Response,
    operation_id="export_quotations_csv",
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}},
)
async def export_quotations_csv(from_: From = None, to: date | None = None) -> Response:
    """CSV for the accountant: one row per line, amounts in rupees (UTF-8 with BOM)."""
    return Response(
        sample_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="quotations.csv"'},
    )


@endpoint(
    router,
    "GET",
    "/reports/summary",
    perm="reports.view",
    tags=["reports"],
    response_model=ReportSummary,
    operation_id="get_report_summary",
)
async def get_report_summary(
    from_: From = None,
    to: date | None = None,
    preset: Preset = None,
    group: Annotated[Literal["day", "week"], Query()] = "day",
) -> ReportSummary:
    """FR-96 summary for the range (cancelled bills excluded from totals)."""
    return data.REPORT_SUMMARY


@endpoint(
    router,
    "GET",
    "/reports/items",
    perm="reports.view",
    tags=["reports"],
    response_model=ReportItems,
    operation_id="get_report_items",
)
async def get_report_items(
    from_: From = None, to: date | None = None, preset: Preset = None
) -> ReportItems:
    """FR-97 item quantities from issued bills."""
    return data.REPORT_ITEMS


@endpoint(
    router,
    "GET",
    "/reports/bills",
    perm="reports.view",
    tags=["reports"],
    response_model=ReportBills,
    operation_id="get_report_bills",
)
async def get_report_bills(
    from_: From = None,
    to: date | None = None,
    preset: Preset = None,
    page: Annotated[int, Query(ge=1)] = 1,
) -> ReportBills:
    """FR-98 bill list."""
    return data.REPORT_BILLS


def _report_file(kind: str, ext: Literal["pdf", "xlsx"]) -> Response:
    name = f"Report-{kind}-2026-12-01-2026-12-07.{ext}"
    if ext == "pdf":
        body, media = sample_pdf(f"{kind} report"), "application/pdf"
    else:
        body = sample_xlsx([["SAMPLE", f"{kind} report (mock data)"]])
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(
        body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


@endpoint(
    router,
    "GET",
    "/reports/summary.pdf",
    perm="reports.view",
    tags=["reports"],
    response_class=Response,
    operation_id="download_report_summary_pdf",
    responses={200: {"content": PDF}},
)
async def download_report_summary_pdf(
    from_: From = None, to: date | None = None, preset: Preset = None
) -> Response:
    """Landscape A4 PDF (the mock returns a one-page SAMPLE file)."""
    return _report_file("summary", "pdf")


@endpoint(
    router,
    "GET",
    "/reports/summary.xlsx",
    perm="reports.view",
    tags=["reports"],
    response_class=Response,
    operation_id="download_report_summary_xlsx",
    responses={200: {"content": XLSX}},
)
async def download_report_summary_xlsx(
    from_: From = None, to: date | None = None, preset: Preset = None
) -> Response:
    """Excel file."""
    return _report_file("summary", "xlsx")


@endpoint(
    router,
    "GET",
    "/reports/items.pdf",
    perm="reports.view",
    tags=["reports"],
    response_class=Response,
    operation_id="download_report_items_pdf",
    responses={200: {"content": PDF}},
)
async def download_report_items_pdf(
    from_: From = None, to: date | None = None, preset: Preset = None
) -> Response:
    return _report_file("items", "pdf")


@endpoint(
    router,
    "GET",
    "/reports/items.xlsx",
    perm="reports.view",
    tags=["reports"],
    response_class=Response,
    operation_id="download_report_items_xlsx",
    responses={200: {"content": XLSX}},
)
async def download_report_items_xlsx(
    from_: From = None, to: date | None = None, preset: Preset = None
) -> Response:
    return _report_file("items", "xlsx")


@endpoint(
    router,
    "GET",
    "/reports/bills.pdf",
    perm="reports.view",
    tags=["reports"],
    response_class=Response,
    operation_id="download_report_bills_pdf",
    responses={200: {"content": PDF}},
)
async def download_report_bills_pdf(
    from_: From = None, to: date | None = None, preset: Preset = None
) -> Response:
    return _report_file("bills", "pdf")


@endpoint(
    router,
    "GET",
    "/reports/bills.xlsx",
    perm="reports.view",
    tags=["reports"],
    response_class=Response,
    operation_id="download_report_bills_xlsx",
    responses={200: {"content": XLSX}},
)
async def download_report_bills_xlsx(
    from_: From = None, to: date | None = None, preset: Preset = None
) -> Response:
    return _report_file("bills", "xlsx")
