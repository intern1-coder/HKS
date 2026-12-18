"""Real bills (A5). Same contract as the mock in `bills.py`.

A bill draft is edited freely until it is issued. Issue allocates the number, freezes a snapshot,
stores the PDF made from it and marks a linked quotation billed, all in one transaction. An issued
bill is never changed, only cancelled. Writers lock the quotation first, then the bill, then the
number counter, always in that order. Bills are internal, not GST invoices: no tax lines (D12).
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db import get_session
from app.domain import bill as bill_rules
from app.domain import quotation as rules
from app.errors import ApiError
from app.models import Bill as BillRow
from app.models import BillEvent, BillItem, Counter, QuotationItem, User
from app.models import Quotation as QuotationRow
from app.pdf.bill import render_bill
from app.pdf.company import with_switches
from app.routes import quotation_api as quotations
from app.routes.added_items import approve_line
from app.routes.catalog_api import fmt_mm
from app.routes.deps import current_user, endpoint
from app.routes.settings_store import settings_row
from app.schemas import bills as schemas
from app.schemas.common import BillStatus, Ref
from app.schemas.quotations import CustomerSnapshot
from app.storage import get_pdf, put_pdf

router = APIRouter(tags=["bills"])
Db = Annotated[AsyncSession, Depends(get_session)]
HEADER_FIELDS = (
    "customer_name",
    "customer_phone",
    "customer_town",
    "customer_address",
    "discount_paise",
    "round_off",
)
COPIED_FIELDS = (
    "position",
    "product_id",
    "variant_id",
    "description",
    "size_label",
    "unit",
    "quantity",
    "length_option",
    "sheet_width_mm",
    "sheet_length_mm",
    "thickness_mm",
    "pricing_basis",
    "rate_paise",
    "note",
    "item_status",
)


def clock() -> datetime:
    """Server time for stamps (tests replace it)."""
    return datetime.now(UTC)


def _invalid(field: str, message: str) -> ApiError:
    return ApiError(
        400,
        "validation_failed",
        "The request is not valid",
        {"fields": [{"field": field, "message": message}]},
    )


def _not_found(what: str = "Bill") -> ApiError:
    return ApiError(404, "not_found", f"{what} not found")


def _refused(current: str, to: str, message: str) -> ApiError:
    return ApiError(409, "invalid_transition", message, {"from": current, "to": to})


# ---- reading ------------------------------------------------------------------------------------


async def _items(db: AsyncSession, bill_id: UUID) -> list[BillItem]:
    found = await db.execute(
        select(BillItem)
        .where(BillItem.bill_id == bill_id)
        .order_by(BillItem.position)
        .execution_options(populate_existing=True)
    )
    return list(found.scalars())


def _line_out(item: BillItem) -> schemas.BillLine:
    return schemas.BillLine(
        id=item.id,
        position=item.position,
        product_id=item.product_id,
        variant_id=item.variant_id,
        description=item.description,
        size_label=item.size_label,
        unit=item.unit,
        quantity=format(item.quantity.normalize(), "f"),
        length_option=item.length_option,
        sheet_width_mm=item.sheet_width_mm,
        sheet_length_mm=item.sheet_length_mm,
        thickness_mm=fmt_mm(item.thickness_mm),
        pricing_basis=item.pricing_basis,
        rate_paise=item.rate_paise,
        actual_grams=item.actual_grams,
        amount_paise=item.amount_paise,
        note=item.note,
        item_status=item.item_status,
    )


def _customer(row: BillRow) -> CustomerSnapshot:
    return CustomerSnapshot(
        customer_id=row.customer_id,
        name=row.customer_name,
        phone=row.customer_phone,
        town=row.customer_town,
        address=row.customer_address,
    )


async def _quotation_number(db: AsyncSession, quotation_id: UUID | None) -> str | None:
    if quotation_id is None:
        return None
    return await db.scalar(select(QuotationRow.number).where(QuotationRow.id == quotation_id))


async def bill_out(db: AsyncSession, row: BillRow) -> schemas.Bill:
    wanted = [i for i in (row.created_by, row.issued_by) if i is not None]
    found = await db.execute(select(User.id, User.full_name).where(User.id.in_(wanted)))
    names = {r[0]: r[1] for r in found}
    return schemas.Bill(
        id=row.id,
        quotation_id=row.quotation_id,
        quotation_number=await _quotation_number(db, row.quotation_id),
        number=row.number,
        status=row.status,
        version=row.version,
        customer=_customer(row),
        items=[_line_out(i) for i in await _items(db, row.id)],
        subtotal_paise=row.subtotal_paise,
        discount_paise=row.discount_paise,
        round_off_paise=row.round_off_paise,
        total_paise=row.total_paise,
        checked_confirmed=row.checked_confirmed,
        created_by=Ref(id=row.created_by, name=names[row.created_by]),
        created_at=row.created_at,
        issued_at=row.issued_at,
        issued_by=Ref(id=row.issued_by, name=names[row.issued_by]) if row.issued_by else None,
        cancelled_at=row.cancelled_at,
        cancel_reason=row.cancel_reason,
        has_pdf=row.pdf_key is not None,
    )


async def _shared(db: AsyncSession, bill_id: UUID) -> BillRow:
    """The row, share-locked until the request ends, so its lines are read from the same save."""
    found = await db.execute(
        select(BillRow).where(BillRow.id == bill_id).with_for_update(read=True)
    )
    row = found.scalar_one_or_none()
    if row is None:
        raise _not_found()
    return row


async def _locked(db: AsyncSession, bill_id: UUID) -> BillRow | None:
    found = await db.execute(
        select(BillRow)
        .where(BillRow.id == bill_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return found.scalar_one_or_none()


async def _locked_with_quotation(
    db: AsyncSession, bill_id: UUID
) -> tuple[BillRow, QuotationRow | None]:
    """Both rows locked, the quotation first. A bill never changes which quotation it came from."""
    quotation_id = await db.scalar(select(BillRow.quotation_id).where(BillRow.id == bill_id))
    quotation = await quotations._locked(db, quotation_id) if quotation_id else None
    row = await _locked(db, bill_id)
    if row is None:
        raise _not_found()
    return row, quotation


def _log(
    db: AsyncSession, bill_id: UUID, request: Request, kind: str, payload: dict[str, Any]
) -> None:
    db.add(
        BillEvent(
            bill_id=bill_id,
            actor_id=current_user(request).id,
            type=kind,
            payload=payload,
            created_at=clock(),
        )
    )


def _missing_weights(lines: Sequence[dict[str, Any]]) -> list[str]:
    return [
        str(line["id"])
        for line in lines
        if line["pricing_basis"] == "per_kg" and line["actual_grams"] is None
    ]


# ---- making and saving drafts --------------------------------------------------------------------


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/bill",
    perm="bills.issue",
    status_code=201,
    errors=(409,),
    response_model=schemas.Bill,
    operation_id="make_bill",
    real=True,
)
async def make_bill(quotation_id: UUID, request: Request, db: Db) -> schemas.Bill:
    """Make bill: an approved quotation becomes a new bill draft with a copy of its lines."""
    quotation = await quotations._locked(db, quotation_id)
    if quotation is None:
        raise _not_found("Quotation")
    existing = await quotations.live_bill(db, quotation_id)
    if existing is not None:
        raise ApiError(
            409, "bill_exists", "This quotation already has a bill", {"bill_id": str(existing[0])}
        )
    if quotation.status != "approved":
        raise _refused(quotation.status, "billed", "Only an approved quotation can be billed")

    source: list[QuotationItem] = await quotations._items(db, quotation_id)
    lines: list[dict[str, Any]] = []
    for item in source:
        values = {name: getattr(item, name) for name in COPIED_FIELDS}
        # Nothing is weighed yet, so a per-kg line is 0 until it is (D49).
        values["amount_paise"] = rules.line_amount(
            item.pricing_basis, item.quantity, item.rate_paise, None
        )
        lines.append({"id": uuid4(), "actual_grams": None, **values})
    subtotal, off, total = bill_rules.totals(
        [line["amount_paise"] for line in lines], quotation.discount_paise, quotation.round_off
    )
    row = BillRow(
        id=uuid4(),
        quotation_id=quotation_id,
        status="draft",
        version=1,
        customer_id=quotation.customer_id,
        customer_name=quotation.customer_name,
        customer_phone=quotation.customer_phone,
        customer_town=quotation.customer_town,
        customer_address=quotation.customer_address,
        subtotal_paise=subtotal,
        discount_paise=quotation.discount_paise,
        round_off=quotation.round_off,
        round_off_paise=off,
        total_paise=total,
        created_by=current_user(request).id,
        created_at=clock(),
    )
    db.add(row)
    await db.flush()
    db.add_all(BillItem(bill_id=row.id, **line) for line in lines)
    await db.flush()
    result = await bill_out(db, row)
    _log(db, row.id, request, "created", {"after": result.model_dump(mode="json")})
    await db.commit()
    return result


async def _line_values(
    db: AsyncSession, index: int, line: schemas.BillLineIn, old: BillItem | None, owner: bool
) -> dict[str, Any]:
    """The column values of one bill line. Only the weighed weight counts, never an estimate."""

    def bad(name: str, message: str) -> ApiError:
        return _invalid(f"items.{index}.{name}", message)

    values = await quotations.checked_line(db, index, line, old, owner)
    grams = line.actual_grams
    if grams is not None:
        if line.pricing_basis == "per_unit":
            raise bad("actual_grams", "is only for lines priced per kg")
        if grams == 0:
            raise bad("actual_grams", "must be above zero")
    amount = rules.line_amount(line.pricing_basis, values["quantity"], line.rate_paise, grams)
    if amount > rules.MAX_PAISE:
        raise bad("rate_paise", "the line amount is too large")
    return {**values, "actual_grams": grams, "amount_paise": amount}


def _kinds(
    row: BillRow | None,
    header: dict[str, Any],
    stored: dict[UUID, BillItem],
    lines: list[dict[str, Any]],
) -> list[str]:
    """The events of one save: `weights_entered` for new weights, `edited` for anything else."""
    weighed = any(
        line["actual_grams"] is not None
        and (line["id"] not in stored or stored[line["id"]].actual_grams != line["actual_grams"])
        for line in lines
    )
    if row is None:
        return ["created", "weights_entered"] if weighed else ["created"]
    other = (
        any(getattr(row, name) != header[name] for name in HEADER_FIELDS)
        or set(stored) != {line["id"] for line in lines}
        or any(
            getattr(stored[line["id"]], name) != line[name]
            for line in lines
            for name in COPIED_FIELDS
        )
        or any(
            line["actual_grams"] is None and stored[line["id"]].actual_grams is not None
            for line in lines
        )
    )
    return ([*(["edited"] if other else []), *(["weights_entered"] if weighed else [])]) or [
        "edited"
    ]


@endpoint(
    router,
    "PUT",
    "/bills/{bill_id}",
    perm="bills.issue",
    errors=(409,),
    response_model=schemas.Bill,
    operation_id="save_bill",
    responses={201: {"model": schemas.Bill, "description": "Created"}},
    real=True,
)
async def save_bill(
    bill_id: UUID, body: schemas.BillIn, request: Request, response: Response, db: Db
) -> schemas.Bill:
    """Create a direct bill draft (no quotation) or update a draft (idempotent by id, `version`)."""
    # Serialises saves of one id, including two first saves of the same new bill.
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(bill_id), 0))))
    row = await _locked(db, bill_id)
    if row is None and body.version is not None:
        raise _not_found()
    if row is not None and row.status != "draft":
        raise _refused(row.status, "draft", "Only a draft bill can be changed")

    ids = [line.id for line in body.items]
    if len(set(ids)) != len(ids):
        raise _invalid("items", "two lines have the same id")
    if ids:
        elsewhere = await db.scalar(
            select(BillItem.id).where(BillItem.id.in_(ids), BillItem.bill_id != bill_id).limit(1)
        )
        if elsewhere is not None:
            raise _invalid(f"items.{ids.index(elsewhere)}.id", "is used by another bill")

    stored = await _items(db, bill_id) if row else []
    old = {item.id: item for item in stored}
    owner = current_user(request).role == "owner"
    lines = [
        await _line_values(db, i, line, old.get(line.id), owner)
        for i, line in enumerate(body.items)
    ]

    customer = body.customer
    address = customer.address
    if row is not None and row.quotation_id is not None:
        # The bill is for the quotation's customer (docs/pdf/bill/README.md).
        sent = (customer.name, customer.phone, customer.town, address or row.customer_address)
        kept = (row.customer_name, row.customer_phone, row.customer_town, row.customer_address)
        if sent != kept:
            raise _invalid("customer", "is the quotation's customer and cannot be changed here")
        address = row.customer_address

    amounts = [line["amount_paise"] for line in lines]
    if sum(amounts) > rules.MAX_PAISE:
        raise _invalid("items", "the total is too large")
    if body.discount_paise > sum(amounts) and not _missing_weights(lines):
        raise _invalid("discount_paise", "is more than the subtotal")
    subtotal, off, total = bill_rules.totals(amounts, body.discount_paise, body.round_off)
    if total > rules.MAX_PAISE:
        raise _invalid("items", "the total is too large")

    header: dict[str, Any] = {
        "customer_name": customer.name,
        "customer_phone": customer.phone,
        "customer_town": customer.town,
        "customer_address": address,
        "discount_paise": body.discount_paise,
        "round_off": body.round_off,
    }
    before: dict[str, Any] | None = None
    if row is not None:
        same_header = all(getattr(row, name) == header[name] for name in HEADER_FIELDS)
        same_lines = len(stored) == len(lines) and all(
            all(getattr(item, name) == value for name, value in line.items())
            for item, line in zip(stored, lines, strict=True)
        )
        if same_header and same_lines:
            return await bill_out(db, row)
        if body.version != row.version:
            server = (await bill_out(db, row)).model_dump(mode="json")
            raise ApiError(
                409, "version_conflict", "Bill changed on another device", {"server": server}
            )
        before = (await bill_out(db, row)).model_dump(mode="json")

    kinds = _kinds(row, header, old, lines)
    if row is None or row.quotation_id is None:
        header["customer_id"] = await quotations._upsert_customer(db, customer)
    header.update(subtotal_paise=subtotal, round_off_paise=off, total_paise=total)
    if row is None:
        row = BillRow(
            id=bill_id,
            status="draft",
            version=1,
            created_by=current_user(request).id,
            created_at=clock(),
            **header,
        )
        db.add(row)
        response.status_code = 201
    else:
        for name, value in header.items():
            setattr(row, name, value)
        row.version += 1

    try:
        await db.flush()
        await db.execute(delete(BillItem).where(BillItem.bill_id == bill_id))
        for item in stored:
            db.expunge(item)
        db.add_all(BillItem(bill_id=bill_id, **line) for line in lines)
        await db.flush()
    except IntegrityError:
        # A line id taken by another save a moment ago, or a catalog row deleted meanwhile.
        await db.rollback()
        raise _invalid("items", "could not be saved; reload and try again") from None
    result = await bill_out(db, row)
    payload: dict[str, Any] = {"after": result.model_dump(mode="json")}
    if before is not None:
        payload["before"] = before
    for kind in kinds:
        _log(db, bill_id, request, kind, payload)
    await db.commit()
    return result


# ---- issue, cancel, discard ----------------------------------------------------------------------


async def _next_number(db: AsyncSession, now: datetime) -> str:
    """One series that never resets, so the counter has the fixed period 0 (D13). The row stays
    locked until the issue commits: a failed issue uses no number."""
    taken = await db.execute(
        insert(Counter)
        .values(series="bill", period=0, next_value=2)
        .on_conflict_do_update(
            index_elements=[Counter.series, Counter.period],
            set_={"next_value": Counter.next_value + 1},
        )
        .returning(Counter.next_value)
    )
    return rules.document_number("bill", rules.number_year(now), taken.scalar_one() - 1)


@endpoint(
    router,
    "POST",
    "/bills/{bill_id}/issue",
    perm="bills.issue",
    errors=(409,),
    response_model=schemas.Bill,
    operation_id="issue_bill",
    real=True,
)
async def issue_bill(
    bill_id: UUID, body: schemas.IssueBillRequest, request: Request, db: Db
) -> schemas.Bill:
    """Issue a draft: number, frozen snapshot, stored PDF; a linked quotation becomes billed."""
    row, quotation = await _locked_with_quotation(db, bill_id)
    if row.status != "draft":
        raise _refused(row.status, "issued", "Only a draft bill can be issued")
    draft = await bill_out(db, row)
    if body.version != row.version:
        raise ApiError(
            409,
            "version_conflict",
            "Bill changed on another device",
            {"server": draft.model_dump(mode="json")},
        )
    if not body.checked:
        raise ApiError(409, "not_checked", "Confirm the items were checked")
    if not draft.items:
        raise _invalid("items", "a bill needs at least one line")
    missing = [
        str(i.id) for i in draft.items if i.pricing_basis == "per_kg" and i.actual_grams is None
    ]
    if missing:
        raise ApiError(
            409, "weights_missing", "Weigh every per-kg line before issuing", {"item_ids": missing}
        )
    if row.discount_paise > row.subtotal_paise:
        raise _invalid("discount_paise", "is more than the subtotal")
    if quotation is not None and quotation.status != "approved":
        raise _refused(quotation.status, "billed", "Only an approved quotation can be billed")

    now = clock()
    number = await _next_number(db, now)
    company = with_switches(await settings_row(db))
    snapshot = schemas.BillSnapshot(
        company=schemas.CompanySnapshot(
            name=company.name,
            phone=company.phone,
            address=company.address,
            email=company.email,
            show_name=company.show_name,
            show_address=company.show_address,
            show_phone=company.show_phone,
            show_email=company.show_email,
        ),
        number=number,
        issued_at=now,
        quotation_number=draft.quotation_number,
        customer=draft.customer,
        items=draft.items,
        subtotal_paise=draft.subtotal_paise,
        discount_paise=draft.discount_paise,
        round_off_paise=draft.round_off_paise,
        total_paise=draft.total_paise,
    )
    key = f"bills/{bill_id}/Bill-{number.replace('/', '-')}.pdf"
    pdf = await run_in_threadpool(render_bill, snapshot)
    await run_in_threadpool(put_pdf, key, pdf)

    row.status, row.number, row.checked_confirmed = "issued", number, True
    row.issued_at, row.issued_by = now, current_user(request).id
    row.snapshot, row.pdf_key = snapshot.model_dump(mode="json"), key
    row.version += 1
    if quotation is not None:
        quotation.status, quotation.billed_at = "billed", now
        quotation.version += 1
        quotations._log(
            db, quotation.id, request, "billed", {"bill_id": str(bill_id), "number": number}
        )
    _log(db, bill_id, request, "issued", {"number": number})
    await db.flush()
    result = await bill_out(db, row)
    await db.commit()
    return result


@endpoint(
    router,
    "POST",
    "/bills/{bill_id}/cancel",
    perm="bills.cancel",
    errors=(409,),
    response_model=schemas.Bill,
    operation_id="cancel_bill",
    real=True,
)
async def cancel_bill(
    bill_id: UUID, body: schemas.CancelBillRequest, request: Request, db: Db
) -> schemas.Bill:
    """Owner cancels an issued bill with a reason; a linked quotation goes back to approved."""
    row, quotation = await _locked_with_quotation(db, bill_id)
    if row.status != "issued":
        raise _refused(row.status, "cancelled", "Only an issued bill can be cancelled")
    row.status, row.cancel_reason = "cancelled", body.reason
    row.cancelled_at, row.cancelled_by = clock(), current_user(request).id
    row.version += 1
    if quotation is not None:
        quotation.status, quotation.billed_at = "approved", None
        quotation.locked = quotation.locks_by_default
        quotation.version += 1
        payload = {"bill_id": str(bill_id), "number": row.number, "reason": body.reason}
        quotations._log(db, quotation.id, request, "bill_cancelled", payload)
    _log(db, bill_id, request, "cancelled", {"reason": body.reason})
    await db.flush()
    result = await bill_out(db, row)
    await db.commit()
    return result


@endpoint(
    router,
    "POST",
    "/bills/{bill_id}/items/{item_id}/approve",
    perm="items.approve",
    errors=(409,),
    response_model=schemas.Bill,
    operation_id="approve_bill_item",
    real=True,
)
async def approve_bill_item(bill_id: UUID, item_id: UUID, db: Db) -> schemas.Bill:
    """Owner approves a pending line of a bill draft: it joins the catalogue and loses its star."""
    row = await _locked(db, bill_id)
    if row is None:
        raise _not_found()
    if row.status != "draft":
        raise _refused(row.status, "draft", "An issued bill is frozen; its lines cannot change")
    item = await db.scalar(
        select(BillItem).where(BillItem.id == item_id, BillItem.bill_id == bill_id)
    )
    if item is None:
        raise _not_found("Item")
    await approve_line(db, item)
    await db.flush()
    result = await bill_out(db, row)
    await db.commit()
    return result


@endpoint(
    router,
    "DELETE",
    "/bills/{bill_id}",
    perm="bills.issue",
    status_code=204,
    errors=(409,),
    operation_id="discard_bill",
    real=True,
)
async def discard_bill(bill_id: UUID, request: Request, db: Db) -> Response:
    """Discard a draft: its creator or the owner (403 `forbidden_role` for anyone else)."""
    row = await _locked(db, bill_id)
    if row is None:
        raise _not_found()
    user = current_user(request)
    if user.role != "owner" and user.id != row.created_by:
        raise ApiError(
            403,
            "forbidden_role",
            "Only the creator of a draft bill or the owner can discard it",
            {"permission": "bills.issue", "reason": "creator_or_owner_only"},
        )
    if row.status != "draft":
        raise ApiError(
            409, "invalid_transition", "Only a draft bill can be discarded", {"from": row.status}
        )
    before = (await bill_out(db, row)).model_dump(mode="json")
    _log(db, bill_id, request, "discarded", {"before": before})
    await db.delete(row)
    await db.commit()
    return Response(status_code=204)


# ---- list, detail, PDF ---------------------------------------------------------------------------


@endpoint(
    router,
    "GET",
    "/bills/{bill_id}",
    perm="quotations.view",
    response_model=schemas.Bill,
    operation_id="get_bill",
    real=True,
)
async def get_bill(bill_id: UUID, db: Db) -> schemas.Bill:
    """A bill with its lines (an issued bill is the frozen snapshot)."""
    return await bill_out(db, await _shared(db, bill_id))


@endpoint(
    router,
    "GET",
    "/bills",
    perm="quotations.view",
    response_model=schemas.BillPage,
    operation_id="list_bills",
    real=True,
)
async def list_bills(
    db: Db,
    status: Annotated[BillStatus | None, Query(description="draft, issued, cancelled")] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    q: Annotated[str | None, Query(description="Search number and customer")] = None,
    source: Annotated[Literal["quotation", "direct"] | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> schemas.BillPage:
    """List bills, newest first. `from` and `to` are IST dates of creation, both included."""
    quotations._no_nul("q", q)
    where: list[Any] = []
    if status is not None:
        where.append(BillRow.status == status)
    if from_ is not None:
        where.append(BillRow.created_at >= quotations._day_start(from_))
    if to is not None:
        where.append(BillRow.created_at < quotations._day_start(to) + timedelta(days=1))
    if source is not None:
        column = BillRow.quotation_id
        where.append(column.is_(None) if source == "direct" else column.is_not(None))
    needle = (q or "").strip()[:100]
    if needle:
        pattern = quotations._like(needle)
        made_from = select(QuotationRow.id).where(QuotationRow.number.ilike(pattern, escape="\\"))
        where.append(
            or_(
                BillRow.number.ilike(pattern, escape="\\"),
                BillRow.quotation_id.in_(made_from),
                BillRow.customer_name.ilike(pattern, escape="\\"),
                BillRow.customer_phone.ilike(pattern, escape="\\"),
            )
        )
    total = await db.scalar(select(func.count()).select_from(BillRow).where(*where)) or 0
    offset = min(page - 1, 1_000_000) * page_size
    return schemas.BillPage(
        items=await quotations.bill_summaries(db, where, offset, page_size),
        page=page,
        page_size=page_size,
        total=total,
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
    real=True,
)
async def get_bill_pdf(bill_id: UUID, db: Db) -> Response:
    """The stored PDF of an issued bill. A cancelled one is made again from its snapshot with a
    CANCELLED watermark; the stored original is kept."""
    row = await _shared(db, bill_id)
    if row.status == "draft" or row.number is None or row.pdf_key is None:
        raise ApiError(409, "pdf_not_available", "The PDF is available once the bill is issued")
    if row.status == "cancelled":
        snapshot = schemas.BillSnapshot.model_validate(row.snapshot)
        pdf = await run_in_threadpool(render_bill, snapshot, True)
    else:
        pdf = await run_in_threadpool(get_pdf, row.pdf_key)
    name = f"Bill-{row.number.replace('/', '-')}.pdf"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
