"""Bills: make from a quotation, direct drafts, issue, cancel, discard and the bill PDF."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response

from app.errors import ApiError
from app.mock import data
from app.mock.files import sample_pdf
from app.routes.deps import endpoint, principal
from app.schemas.bills import (
    Bill,
    BillIn,
    BillPage,
    CancelBillRequest,
    IssueBillRequest,
)
from app.schemas.common import BillStatus
from app.schemas.quotations import CustomerSnapshot

router = APIRouter(tags=["bills"])


def _get(bill_id: UUID) -> Bill:
    b = data.BILLS.get(bill_id)
    if b is None:
        raise ApiError(404, "not_found", "Bill not found")
    return b


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/bill",
    perm="bills.issue",
    status_code=201,
    errors=(409,),
    response_model=Bill,
    operation_id="make_bill",
)
async def make_bill(quotation_id: UUID) -> Bill:
    """Make bill: an approved quotation becomes a new bill draft with a copy of its lines."""
    q = data.QUOTATIONS.get(quotation_id)
    if q is None:
        raise ApiError(404, "not_found", "Quotation not found")
    if q.status != "approved" and q.bill_id is None:
        raise ApiError(
            409,
            "invalid_transition",
            "Only an approved quotation can be billed",
            {"from": q.status, "to": "billed"},
        )
    if q.bill_id is not None:
        raise ApiError(
            409, "bill_exists", "This quotation already has a bill", {"bill_id": str(q.bill_id)}
        )
    return data.bill_from_quotation(q)


@endpoint(
    router,
    "PUT",
    "/bills/{bill_id}",
    perm="bills.issue",
    errors=(409,),
    response_model=Bill,
    operation_id="save_bill",
    responses={201: {"model": Bill, "description": "Created"}},
)
async def save_bill(bill_id: UUID, body: BillIn, response: Response) -> Bill:
    """Create a direct bill draft (no quotation) or update a draft (idempotent by id, `version`)."""
    snap = CustomerSnapshot(
        customer_id=None,
        name=body.customer.name,
        phone=body.customer.phone,
        town=body.customer.town,
        address=body.customer.address,
    )
    current = data.BILLS.get(bill_id)
    if current is None:
        response.status_code = 201
        return data.B_UNWEIGHED.model_copy(update={"id": bill_id, "version": 1, "customer": snap})
    if current.status != "draft":
        raise ApiError(
            409,
            "invalid_transition",
            "Only a draft bill can be changed",
            {"from": current.status, "to": "draft"},
        )
    if body.version != current.version:
        raise ApiError(
            409,
            "version_conflict",
            "Bill changed on another device",
            {"server": current.model_dump(mode="json")},
        )
    return current.model_copy(update={"version": current.version + 1, "customer": snap})


@endpoint(
    router,
    "POST",
    "/bills/{bill_id}/issue",
    perm="bills.issue",
    errors=(409,),
    response_model=Bill,
    operation_id="issue_bill",
)
async def issue_bill(bill_id: UUID, body: IssueBillRequest) -> Bill:
    """Issue a draft: number, frozen snapshot, stored PDF; a linked quotation becomes billed."""
    b = _get(bill_id)
    if b.status != "draft":
        raise ApiError(
            409,
            "invalid_transition",
            "Only a draft bill can be issued",
            {"from": b.status, "to": "issued"},
        )
    if body.version != b.version:
        raise ApiError(
            409,
            "version_conflict",
            "Bill changed on another device",
            {"server": b.model_dump(mode="json")},
        )
    if not body.checked:
        raise ApiError(409, "not_checked", "Confirm the items were checked")
    missing = [str(i.id) for i in b.items if i.pricing_basis == "per_kg" and i.actual_grams is None]
    if missing:
        raise ApiError(
            409, "weights_missing", "Weigh every per-kg line before issuing", {"item_ids": missing}
        )
    return b.model_copy(
        update={
            "status": "issued",
            "number": "LE/B/0003",
            "checked_confirmed": True,
            "issued_at": data.ts(7, 13),
            "issued_by": data.SALES_REF,
            "has_pdf": True,
            "version": b.version + 1,
        }
    )


@endpoint(
    router,
    "POST",
    "/bills/{bill_id}/items/{item_id}/approve",
    perm="items.approve",
    errors=(409,),
    response_model=Bill,
    operation_id="approve_bill_item",
)
async def approve_bill_item(bill_id: UUID, item_id: UUID) -> Bill:
    """Owner approves a pending line of a bill draft: it joins the catalogue and loses its star."""
    b = _get(bill_id)
    if b.status != "draft":
        raise ApiError(
            409,
            "invalid_transition",
            "An issued bill is frozen; its lines cannot change",
            {"from": b.status, "to": "draft"},
        )
    if all(item.id != item_id for item in b.items):
        raise ApiError(404, "not_found", "Item not found")
    return b


@endpoint(
    router,
    "DELETE",
    "/bills/{bill_id}",
    perm="bills.issue",
    status_code=204,
    errors=(409,),
    operation_id="discard_bill",
)
async def discard_bill(bill_id: UUID, request: Request) -> Response:
    """Discard a draft: its creator or the owner (403 `forbidden_role` for anyone else).

    The sample drafts were created by the sample sales user, so in the mock only `sales` and
    `owner` may discard.
    """
    b = _get(bill_id)
    if principal(request).role not in ("owner", "sales"):
        raise ApiError(
            403,
            "forbidden_role",
            "Only the creator of a draft bill or the owner can discard it",
            {"permission": "bills.issue", "reason": "creator_or_owner_only"},
        )
    if b.status != "draft":
        raise ApiError(
            409,
            "invalid_transition",
            "Only a draft bill can be discarded",
            {"from": b.status},
        )
    return Response(status_code=204)


@endpoint(
    router,
    "GET",
    "/bills/{bill_id}",
    perm="quotations.view",
    response_model=Bill,
    operation_id="get_bill",
)
async def get_bill(bill_id: UUID) -> Bill:
    """A bill with its lines (an issued bill is the frozen snapshot)."""
    return _get(bill_id)


@endpoint(
    router,
    "GET",
    "/bills",
    perm="quotations.view",
    response_model=BillPage,
    operation_id="list_bills",
)
async def list_bills(
    status: Annotated[BillStatus | None, Query(description="draft, issued, cancelled")] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    q: Annotated[str | None, Query(description="Search number and customer")] = None,
    source: Annotated[Literal["quotation", "direct"] | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> BillPage:
    """List bills."""
    found = []
    for b in data.BILLS.values():
        s = data.bill_summary(b)
        text = (
            f"{s.number or ''} {s.quotation_number or ''} {s.customer_name} {s.customer_phone}"
        ).lower()
        if (
            (status is None or s.status == status)
            and (from_ is None or s.created_at.date() >= from_)
            and (to is None or s.created_at.date() <= to)
            and (source is None or s.source == source)
            and (not q or q.lower() in text)
        ):
            found.append(s)
    items, total = data.page(found, page, page_size)
    return BillPage(items=items, page=page, page_size=page_size, total=total)


@endpoint(
    router,
    "POST",
    "/bills/{bill_id}/cancel",
    perm="bills.cancel",
    errors=(409,),
    response_model=Bill,
    operation_id="cancel_bill",
)
async def cancel_bill(bill_id: UUID, body: CancelBillRequest) -> Bill:
    """Owner cancels an issued bill with a reason; a linked quotation goes back to approved."""
    b = _get(bill_id)
    if b.status != "issued":
        raise ApiError(
            409,
            "invalid_transition",
            "Only an issued bill can be cancelled",
            {"from": b.status, "to": "cancelled"},
        )
    return b.model_copy(
        update={
            "status": "cancelled",
            "cancelled_at": data.ts(7, 14),
            "cancel_reason": body.reason,
            "version": b.version + 1,
        }
    )


@endpoint(
    router,
    "GET",
    "/bills/{bill_id}/pdf",
    perm="quotations.view",
    errors=(409,),
    response_class=Response,
    operation_id="get_bill_pdf",
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
async def get_bill_pdf(bill_id: UUID) -> Response:
    """The stored PDF of an issued or cancelled bill (the mock returns a one-page SAMPLE file)."""
    b = _get(bill_id)
    if b.status == "draft" or b.number is None:
        raise ApiError(409, "pdf_not_available", "The PDF is available once the bill is issued")
    name = f"Bill-{b.number.replace('/', '-')}.pdf"
    return Response(
        sample_pdf(b.number),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
