"""Customers, quotations and the quotation PDF (mock data). The real routes are in
`quotation_api.py`."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response

from app.errors import ApiError
from app.mock import data
from app.mock.auth import has_permission
from app.mock.files import sample_pdf
from app.routes.deps import endpoint, principal
from app.schemas.common import QuotationStatus
from app.schemas.misc import CustomerDetail, CustomerPage
from app.schemas.quotations import (
    CancelRequest,
    CustomerSnapshot,
    LockRequest,
    Quotation,
    QuotationEvent,
    QuotationIn,
    QuotationPage,
    QuotationSummary,
)

router = APIRouter(tags=["quotations"])
Page = Annotated[int, Query(ge=1, le=1_000_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]


def _get(quotation_id: UUID) -> Quotation:
    q = data.QUOTATIONS.get(quotation_id)
    if q is None:
        raise ApiError(404, "not_found", "Quotation not found")
    return q


def _conflict(server: Quotation) -> ApiError:
    return ApiError(
        409,
        "version_conflict",
        "Quotation changed on another device",
        {"server": server.model_dump(mode="json")},
    )


@endpoint(
    router,
    "GET",
    "/customers",
    perm="quotations.view",
    response_model=CustomerPage,
    operation_id="list_customers",
)
async def list_customers(
    phone: Annotated[str | None, Query(description="Phone, +91XXXXXXXXXX")] = None,
    q: Annotated[str | None, Query(description="Search in name and town", max_length=100)] = None,
    page: Page = 1,
    page_size: PageSize = 25,
) -> CustomerPage:
    """Look customers up by phone or name."""
    found = [
        c
        for c in data.CUSTOMERS
        if (phone is None or c.phone == phone)
        and (not q or q.lower() in f"{c.name} {c.town}".lower())
    ]
    items, total = data.page(found, page, page_size)
    return CustomerPage(items=items, page=page, page_size=page_size, total=total)


@endpoint(
    router,
    "GET",
    "/customers/{customer_id}",
    perm="quotations.view",
    response_model=CustomerDetail,
    operation_id="get_customer",
)
async def get_customer(customer_id: UUID) -> CustomerDetail:
    """A customer with the history of their quotations and bills."""
    c = data.CUSTOMER_BY_ID.get(customer_id)
    if c is None:
        raise ApiError(404, "not_found", "Customer not found")
    return CustomerDetail(
        **c.model_dump(),
        quotations=[
            data.quotation_summary(q)
            for q in data.QUOTATIONS.values()
            if q.customer.customer_id == c.id
        ],
        bills=[data.bill_summary(b) for b in data.BILLS.values() if b.customer.customer_id == c.id],
    )


@endpoint(
    router,
    "GET",
    "/quotations",
    perm="quotations.view",
    response_model=QuotationPage,
    operation_id="list_quotations",
)
async def list_quotations(
    status: Annotated[
        QuotationStatus | None, Query(description="draft, confirmed, approved, billed, cancelled")
    ] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    salesperson: UUID | None = None,
    town: Annotated[str | None, Query(max_length=100)] = None,
    q: Annotated[
        str | None, Query(description="Search number, customer name, phone", max_length=100)
    ] = None,
    page: Page = 1,
    page_size: PageSize = 25,
) -> QuotationPage:
    """List and search quotations."""
    found: list[QuotationSummary] = []
    for x in data.QUOTATIONS.values():
        text = f"{x.number} {x.customer.name} {x.customer.phone}".lower()
        if (
            (status is None or x.status == status)
            and (from_ is None or x.quoted_at.date() >= from_)
            and (to is None or x.quoted_at.date() <= to)
            and (salesperson is None or x.salesperson.id == salesperson)
            and (town is None or x.customer.town.lower() == town.lower())
            and (not q or q.lower() in text)
        ):
            found.append(data.quotation_summary(x))
    items, total = data.page(found, page, page_size)
    return QuotationPage(items=items, page=page, page_size=page_size, total=total)


@endpoint(
    router,
    "GET",
    "/quotations/{quotation_id}",
    perm="quotations.view",
    response_model=Quotation,
    operation_id="get_quotation",
)
async def get_quotation(quotation_id: UUID) -> Quotation:
    """One quotation with its lines and server totals."""
    return _get(quotation_id)


@endpoint(
    router,
    "GET",
    "/quotations/{quotation_id}/events",
    perm="quotations.view",
    response_model=list[QuotationEvent],
    operation_id="list_quotation_events",
)
async def list_quotation_events(quotation_id: UUID) -> list[QuotationEvent]:
    """Activity log."""
    return data.quotation_events(_get(quotation_id))


@endpoint(
    router,
    "PUT",
    "/quotations/{quotation_id}",
    perm="quotations.edit",
    errors=(409,),
    response_model=Quotation,
    operation_id="save_quotation",
    responses={201: {"model": Quotation, "description": "Created"}},
)
async def save_quotation(quotation_id: UUID, body: QuotationIn, response: Response) -> Quotation:
    """Create or update a quotation (idempotent by id, optimistic `version`).

    The mock validates the body and the version rules, then returns fixed sample lines and totals.
    """
    snap = CustomerSnapshot(
        customer_id=None,
        name=body.customer.name,
        phone=body.customer.phone,
        town=body.customer.town,
        address=body.customer.address,
    )
    current = data.QUOTATIONS.get(quotation_id)
    if current is None:
        response.status_code = 201
        return data.Q_DRAFT.model_copy(
            update={"id": quotation_id, "number": "LE/QTN/2026/006", "version": 1, "customer": snap}
        )
    if current.locked or current.bill_id is not None:
        raise ApiError(409, "quotation_locked", "This quotation cannot be changed")
    if body.version != current.version:
        raise _conflict(current)
    update: dict[str, object] = {"version": current.version + 1, "customer": snap}
    if current.status == "confirmed":
        update.update(status="draft", confirmed_at=None)
    elif current.status == "approved":
        update["revision"] = current.revision + 1
    return current.model_copy(update=update)


def _transition(q: Quotation, allowed: tuple[str, ...], to: str, **stamp: object) -> Quotation:
    if q.status not in allowed:
        raise ApiError(
            409,
            "invalid_transition",
            f"A {q.status} quotation cannot become {to}",
            {"from": q.status, "to": to},
        )
    update = {"status": to, "version": q.version + 1, "locked": True, **stamp}
    return q.model_copy(update=update)


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/confirm",
    perm="quotations.edit",
    errors=(409,),
    response_model=Quotation,
    operation_id="confirm_quotation",
)
async def confirm_quotation(quotation_id: UUID) -> Quotation:
    """draft to confirmed."""
    return _transition(_get(quotation_id), ("draft",), "confirmed", confirmed_at=data.ts(7, 10))


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/approve",
    perm="quotations.approve",
    errors=(409,),
    response_model=Quotation,
    operation_id="approve_quotation",
)
async def approve_quotation(quotation_id: UUID) -> Quotation:
    """confirmed to approved (the green tick)."""
    return _transition(
        _get(quotation_id),
        ("confirmed",),
        "approved",
        approved_at=data.ts(7, 11),
        approved_by=data.SALES_REF,
        can_make_bill=True,
        expires_in_days=None,
    )


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/cancel",
    perm="quotations.edit",
    conditional=("quotations.cancel_approved",),
    errors=(409,),
    response_model=Quotation,
    operation_id="cancel_quotation",
)
async def cancel_quotation(
    quotation_id: UUID, request: Request, body: CancelRequest | None = None
) -> Quotation:
    """Cancel. Approved quotations need `quotations.cancel_approved` (owner) and no bill."""
    q = _get(quotation_id)
    if q.status == "approved":
        if not has_permission(principal(request).role, "quotations.cancel_approved"):
            raise ApiError(
                403,
                "forbidden_role",
                "Only the owner can cancel an approved quotation",
                {"permission": "quotations.cancel_approved"},
            )
        if q.bill_id is not None:
            raise ApiError(409, "quotation_locked", "This quotation has a bill")
    if q.status == "billed":
        raise ApiError(409, "quotation_locked", "This quotation has a bill")
    return _transition(
        q,
        ("draft", "confirmed", "approved"),
        "cancelled",
        cancelled_at=data.ts(7, 12),
        can_make_bill=False,
    )


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/items/{item_id}/approve",
    perm="items.approve",
    response_model=Quotation,
    operation_id="approve_quotation_item",
)
async def approve_quotation_item(quotation_id: UUID, item_id: UUID) -> Quotation:
    """Owner approves a pending line: it joins the catalogue and loses its star."""
    q = _get(quotation_id)
    if all(item.id != item_id for item in q.items):
        raise ApiError(404, "not_found", "Item not found")
    return q


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/lock",
    perm="quotations.edit",
    errors=(409,),
    response_model=Quotation,
    operation_id="lock_quotation",
)
async def lock_quotation(quotation_id: UUID, body: LockRequest) -> Quotation:
    """Lock or unlock a confirmed or approved quotation. Confirming and approving lock it again."""
    q = _get(quotation_id)
    if q.status in ("billed", "cancelled"):
        raise ApiError(409, "quotation_locked", "This quotation cannot be changed")
    if q.status == "draft":
        wanted = "locked" if body.locked else "unlocked"
        raise ApiError(
            409,
            "invalid_transition",
            f"A draft quotation cannot become {wanted}",
            {"from": q.status, "to": wanted},
        )
    if q.locked == body.locked:
        return q
    return q.model_copy(update={"locked": body.locked, "version": q.version + 1})


@endpoint(
    router,
    "GET",
    "/quotations/{quotation_id}/pdf",
    perm="quotations.view",
    errors=(409,),
    response_class=Response,
    operation_id="get_quotation_pdf",
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
async def get_quotation_pdf(quotation_id: UUID) -> Response:
    """The quotation PDF, from `confirmed` onward (the mock returns a one-page SAMPLE file)."""
    q = _get(quotation_id)
    if q.confirmed_at is None:
        raise ApiError(
            409, "pdf_not_available", "The PDF is available once the quotation is confirmed"
        )
    name = f"Quotation-{(q.number or 'draft').replace('/', '-')}.pdf"
    return Response(
        sample_pdf(q.number or "quotation"),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
