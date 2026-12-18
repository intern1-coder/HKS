"""Real customers and quotations (A4). Same contract as the mock in `quotations.py`.

The server owns numbers, times, amounts, totals and statuses (docs/BUSINESS_RULES.md). Every change
writes a `quotation_events` row; a change of content also marks the quotation `edited` (D56).
Writers take the quotation's advisory or row lock first, then the customer row, then the number
counter, always in that order.
"""

import re
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.db import get_session
from app.domain import quotation as rules
from app.domain.permissions import has_permission
from app.errors import ApiError
from app.models import (
    Bill,
    BillItem,
    Counter,
    Product,
    ProductVariant,
    QuotationEvent,
    QuotationItem,
    User,
)
from app.models import Customer as CustomerRow
from app.models import Quotation as QuotationRow
from app.pdf.company import with_switches
from app.pdf.render import render_quotation
from app.routes.added_items import add_to_catalogue, approve_line, came_from_here
from app.routes.catalog_api import fmt_mm
from app.routes.deps import current_user, endpoint
from app.routes.settings_store import keep_days, settings_row
from app.schemas import quotations as schemas
from app.schemas.bills import BillLineIn, BillSummary
from app.schemas.common import QuotationStatus, Ref
from app.schemas.misc import CustomerDetail, CustomerPage

router = APIRouter(tags=["quotations"])
Db = Annotated[AsyncSession, Depends(get_session)]
Page = Annotated[int, Query(ge=1, le=1_000_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]
Search = Annotated[str | None, Query(max_length=100)]
CATALOG_FIELDS = ("length_option", "sheet_width_mm", "sheet_length_mm", "thickness_mm")
HEADER_FIELDS = (
    "customer_name",
    "customer_phone",
    "customer_town",
    "customer_address",
    "discount_paise",
    "round_off",
    "notes",
    "internal_notes",
)


# A line as sent and as stored, on a quotation or a bill.
Lines = schemas.LineIn | BillLineIn
Stored = QuotationItem | BillItem


def clock() -> datetime:
    """Server time for numbers and stamps (tests replace it)."""
    return datetime.now(UTC)


def _invalid(field: str, message: str) -> ApiError:
    return ApiError(
        400,
        "validation_failed",
        "The request is not valid",
        {"fields": [{"field": field, "message": message}]},
    )


def _not_found(what: str = "Quotation") -> ApiError:
    return ApiError(404, "not_found", f"{what} not found")


def _quantity_text(value: Decimal) -> str:
    return format(value.normalize(), "f")


# ---- reading ------------------------------------------------------------------------------------


async def _items(db: AsyncSession, quotation_id: UUID) -> list[QuotationItem]:
    found = await db.execute(
        select(QuotationItem)
        .where(QuotationItem.quotation_id == quotation_id)
        .order_by(QuotationItem.position)
        .execution_options(populate_existing=True)
    )
    return list(found.scalars())


async def _names(db: AsyncSession, ids: Sequence[UUID | None]) -> dict[UUID, str]:
    wanted = {i for i in ids if i is not None}
    found = await db.execute(select(User.id, User.full_name).where(User.id.in_(wanted)))
    return {row[0]: row[1] for row in found}


async def live_bill(db: AsyncSession, quotation_id: UUID) -> tuple[UUID, str | None] | None:
    """(id, number) of the quotation's draft or issued bill, if it has one."""
    found = await db.execute(
        select(Bill.id, Bill.number).where(
            Bill.quotation_id == quotation_id, Bill.status.in_(("draft", "issued"))
        )
    )
    one = found.first()
    return (one[0], one[1]) if one else None


async def _bill_numbers(db: AsyncSession, ids: Sequence[UUID]) -> dict[UUID, str]:
    found = await db.execute(
        select(Bill.quotation_id, Bill.number).where(
            Bill.quotation_id.in_(ids), Bill.status == "issued"
        )
    )
    return {row[0]: row[1] for row in found if row[0] is not None and row[1] is not None}


async def bill_summaries(
    db: AsyncSession, where: Sequence[Any], offset: int = 0, limit: int | None = None
) -> list[BillSummary]:
    """Bills newest first, with the number of the quotation each was made from."""
    found = await db.execute(
        select(Bill, QuotationRow.number)
        .outerjoin(QuotationRow, QuotationRow.id == Bill.quotation_id)
        .where(*where)
        .order_by(Bill.created_at.desc(), Bill.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        BillSummary(
            id=b.id,
            number=b.number,
            quotation_number=quotation_number,
            status=b.status,
            source="quotation" if b.quotation_id else "direct",
            customer_name=b.customer_name,
            customer_phone=b.customer_phone,
            customer_town=b.customer_town,
            total_paise=b.total_paise,
            created_at=b.created_at,
            issued_at=b.issued_at,
        )
        for b, quotation_number in found
    ]


def _is_locked(row: QuotationRow, has_bill: bool) -> bool:
    """Billed, cancelled and with a bill: always. Confirmed and approved while their lock is on;
    drafts never."""
    if row.status in ("billed", "cancelled") or has_bill:
        return True
    return row.status in ("confirmed", "approved") and row.locked


def _line_out(item: QuotationItem) -> schemas.Line:
    return schemas.Line(
        id=item.id,
        position=item.position,
        product_id=item.product_id,
        variant_id=item.variant_id,
        description=item.description,
        size_label=item.size_label,
        unit=item.unit,
        quantity=_quantity_text(item.quantity),
        length_option=item.length_option,
        sheet_width_mm=item.sheet_width_mm,
        sheet_length_mm=item.sheet_length_mm,
        thickness_mm=fmt_mm(item.thickness_mm),
        pricing_basis=item.pricing_basis,
        rate_paise=item.rate_paise,
        estimated_grams=item.estimated_grams,
        amount_paise=item.amount_paise,
        is_estimate=item.is_estimate,
        note=item.note,
        item_status=item.item_status,
    )


async def quotation_out(db: AsyncSession, row: QuotationRow) -> schemas.Quotation:
    names = await _names(db, [row.salesperson_id, row.approved_by])
    bill = await live_bill(db, row.id)
    days = await keep_days(db)
    return schemas.Quotation(
        id=row.id,
        number=row.number,
        revision=row.revision,
        version=row.version,
        status=row.status,
        locked=_is_locked(row, bill is not None),
        customer=schemas.CustomerSnapshot(
            customer_id=row.customer_id,
            name=row.customer_name,
            phone=row.customer_phone,
            town=row.customer_town,
            address=row.customer_address,
        ),
        salesperson=Ref(id=row.salesperson_id, name=names[row.salesperson_id]),
        items=[_line_out(i) for i in await _items(db, row.id)],
        subtotal_paise=row.subtotal_paise,
        discount_paise=row.discount_paise,
        round_off_paise=row.round_off_paise,
        total_paise=row.total_paise,
        has_estimates=row.has_estimates,
        notes=row.notes,
        internal_notes=row.internal_notes,
        enquiry_id=None,
        quoted_at=row.quoted_at,
        confirmed_at=row.confirmed_at,
        approved_at=row.approved_at,
        approved_by=(
            Ref(id=row.approved_by, name=names[row.approved_by]) if row.approved_by else None
        ),
        billed_at=row.billed_at,
        cancelled_at=row.cancelled_at,
        expires_in_days=rules.expires_in_days(row.status, row.quoted_at, clock(), days),
        bill_id=bill[0] if bill else None,
        can_make_bill=row.status == "approved" and bill is None,
        edited=row.edited,
        edited_at=row.edited_at,
        edited_by=row.edited_by,
    )


def _summary_out(
    row: QuotationRow, salesperson: str, bill_number: str | None, days: int
) -> schemas.QuotationSummary:
    return schemas.QuotationSummary(
        id=row.id,
        number=row.number,
        status=row.status,
        customer_name=row.customer_name,
        customer_phone=row.customer_phone,
        customer_town=row.customer_town,
        total_paise=row.total_paise,
        has_estimates=row.has_estimates,
        salesperson_name=salesperson,
        quoted_at=row.quoted_at,
        approved_at=row.approved_at,
        bill_number=bill_number,
        expires_in_days=rules.expires_in_days(row.status, row.quoted_at, clock(), days),
        edited=row.edited,
        edited_at=row.edited_at,
        edited_by=row.edited_by,
    )


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _no_nul(field: str, value: str | None) -> None:
    if value is not None and "\x00" in value:
        raise _invalid(field, "must not contain a NUL character")


def _day_start(day: date) -> datetime:
    day = min(max(day, date(2000, 1, 1)), date(9000, 1, 1))
    return datetime.combine(day, time(), rules.IST)


# ---- customers ----------------------------------------------------------------------------------


def _customer_out(row: CustomerRow) -> schemas.Customer:
    return schemas.Customer(
        id=row.id,
        name=row.name,
        phone=row.phone,
        town=row.town,
        address=row.address,
        notes=row.notes,
    )


@endpoint(
    router,
    "GET",
    "/customers",
    perm="quotations.view",
    response_model=CustomerPage,
    operation_id="list_customers",
    real=True,
)
async def list_customers(
    db: Db,
    phone: Annotated[str | None, Query(description="Phone, +91XXXXXXXXXX")] = None,
    q: Annotated[str | None, Query(description="Search in name and town", max_length=100)] = None,
    page: Page = 1,
    page_size: PageSize = 25,
) -> CustomerPage:
    """Look customers up by phone or name."""
    where: list[Any] = []
    if phone is not None:
        try:
            # A "+" that was not URL-encoded arrives as a space.
            where.append(CustomerRow.phone == rules.normalise_phone(phone))
        except ValueError as err:
            raise _invalid("phone", str(err)) from None
    _no_nul("q", q)
    if q and q.strip():
        pattern = _like(q.strip())
        where.append(
            or_(
                CustomerRow.name.ilike(pattern, escape="\\"),
                CustomerRow.town.ilike(pattern, escape="\\"),
            )
        )
    total = await db.scalar(select(func.count()).select_from(CustomerRow).where(*where)) or 0
    found = await db.execute(
        select(CustomerRow)
        .where(*where)
        .order_by(CustomerRow.name, CustomerRow.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return CustomerPage(
        items=[_customer_out(c) for c in found.scalars()],
        page=page,
        page_size=page_size,
        total=total,
    )


@endpoint(
    router,
    "GET",
    "/customers/{customer_id}",
    perm="quotations.view",
    response_model=CustomerDetail,
    operation_id="get_customer",
    real=True,
)
async def get_customer(customer_id: UUID, db: Db) -> CustomerDetail:
    """A customer with the history of their quotations and bills."""
    row = await db.get(CustomerRow, customer_id)
    if row is None:
        raise _not_found("Customer")
    found = await db.execute(
        select(QuotationRow, User.full_name)
        .join(User, User.id == QuotationRow.salesperson_id)
        .where(QuotationRow.customer_id == row.id)
        .order_by(QuotationRow.quoted_at.desc(), QuotationRow.number.desc())
    )
    rows = found.all()
    numbers = await _bill_numbers(db, [q.id for q, _ in rows])
    days = await keep_days(db)
    return CustomerDetail(
        **_customer_out(row).model_dump(),
        quotations=[_summary_out(q, name, numbers.get(q.id), days) for q, name in rows],
        bills=await bill_summaries(db, [Bill.customer_id == row.id]),
    )


# ---- quotation list and detail -------------------------------------------------------------------


@endpoint(
    router,
    "GET",
    "/quotations",
    perm="quotations.view",
    response_model=schemas.QuotationPage,
    operation_id="list_quotations",
    real=True,
)
async def list_quotations(
    db: Db,
    status: Annotated[
        QuotationStatus | None, Query(description="draft, confirmed, approved, billed, cancelled")
    ] = None,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    salesperson: UUID | None = None,
    town: Search = None,
    q: Annotated[
        str | None, Query(description="Search number, customer name, phone", max_length=100)
    ] = None,
    page: Page = 1,
    page_size: PageSize = 25,
) -> schemas.QuotationPage:
    """List and search quotations, newest first. `from` and `to` are IST dates, both included."""
    _no_nul("town", town)
    _no_nul("q", q)
    where: list[Any] = []
    if status is not None:
        where.append(QuotationRow.status == status)
    if from_ is not None:
        where.append(QuotationRow.quoted_at >= _day_start(from_))
    if to is not None:
        where.append(QuotationRow.quoted_at < _day_start(to) + timedelta(days=1))
    if salesperson is not None:
        where.append(QuotationRow.salesperson_id == salesperson)
    if town is not None:
        where.append(func.lower(QuotationRow.customer_town) == town.strip().lower())
    needle = (q or "").strip()
    if needle:
        pattern = _like(needle)
        matches = [
            QuotationRow.number.ilike(pattern, escape="\\"),
            QuotationRow.customer_name.ilike(pattern, escape="\\"),
            QuotationRow.customer_phone.ilike(pattern, escape="\\"),
        ]
        if re.fullmatch(r"[0-9 +\-]+", needle) and (digits := re.sub(r"[ \-]", "", needle)):
            matches.append(QuotationRow.customer_phone.ilike(_like(digits), escape="\\"))
        where.append(or_(*matches))
    total = await db.scalar(select(func.count()).select_from(QuotationRow).where(*where)) or 0
    found = await db.execute(
        select(QuotationRow, User.full_name)
        .join(User, User.id == QuotationRow.salesperson_id)
        .where(*where)
        .order_by(QuotationRow.quoted_at.desc(), QuotationRow.number.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = found.all()
    numbers = await _bill_numbers(db, [row.id for row, _ in rows])
    days = await keep_days(db)
    return schemas.QuotationPage(
        items=[_summary_out(row, name, numbers.get(row.id), days) for row, name in rows],
        page=page,
        page_size=page_size,
        total=total,
    )


async def _get(db: AsyncSession, quotation_id: UUID) -> QuotationRow:
    row = await db.get(QuotationRow, quotation_id)
    if row is None:
        raise _not_found()
    return row


async def _shared(db: AsyncSession, quotation_id: UUID) -> QuotationRow:
    """The row, share-locked until the request ends, so its lines are read from the same save."""
    found = await db.execute(
        select(QuotationRow).where(QuotationRow.id == quotation_id).with_for_update(read=True)
    )
    row = found.scalar_one_or_none()
    if row is None:
        raise _not_found()
    return row


async def _locked(db: AsyncSession, quotation_id: UUID) -> QuotationRow | None:
    found = await db.execute(
        select(QuotationRow)
        .where(QuotationRow.id == quotation_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return found.scalar_one_or_none()


@endpoint(
    router,
    "GET",
    "/quotations/{quotation_id}",
    perm="quotations.view",
    response_model=schemas.Quotation,
    operation_id="get_quotation",
    real=True,
)
async def get_quotation(quotation_id: UUID, db: Db) -> schemas.Quotation:
    """One quotation with its lines and server totals."""
    return await quotation_out(db, await _shared(db, quotation_id))


@endpoint(
    router,
    "GET",
    "/quotations/{quotation_id}/events",
    perm="quotations.view",
    response_model=list[schemas.QuotationEvent],
    operation_id="list_quotation_events",
    real=True,
)
async def list_quotation_events(quotation_id: UUID, db: Db) -> list[schemas.QuotationEvent]:
    """Activity log, oldest first."""
    await _get(db, quotation_id)
    found = await db.execute(
        select(QuotationEvent, User.full_name)
        .join(User, User.id == QuotationEvent.actor_id)
        .where(QuotationEvent.quotation_id == quotation_id)
        .order_by(QuotationEvent.created_at, QuotationEvent.id)
    )
    return [
        schemas.QuotationEvent(
            id=e.id,
            type=e.type,
            actor=Ref(id=e.actor_id, name=name),
            created_at=e.created_at,
            payload=e.payload,
        )
        for e, name in found
    ]


# ---- saving -------------------------------------------------------------------------------------


def _log(
    db: AsyncSession, quotation_id: UUID, request: Request, kind: str, payload: dict[str, Any]
) -> None:
    db.add(
        QuotationEvent(
            quotation_id=quotation_id,
            actor_id=current_user(request).id,
            type=kind,
            payload=payload,
            created_at=clock(),
        )
    )


def _catalog_value(line: Lines, name: str) -> Any:
    value = getattr(line, name)
    return Decimal(value) if name == "thickness_mm" and value is not None else value


def _unchanged_reference(line: Lines, old: Stored | None) -> bool:
    """True when the line points at the same product and size as stored, with the same values.
    Such a line stays as it was quoted, whatever happened to the catalog since."""
    if old is None or line.product_id is None:
        return False
    if (old.product_id, old.variant_id) != (line.product_id, line.variant_id):
        return False
    if (old.unit, old.pricing_basis) != (line.unit, line.pricing_basis):
        return False
    if line.variant_id is None:
        return True
    return all(_catalog_value(line, name) in (None, getattr(old, name)) for name in CATALOG_FIELDS)


def _same_sizes(line: Lines, old: Stored) -> bool:
    """The unit, basis and any sizes sent are those of the stored line."""
    return (old.unit, old.pricing_basis) == (line.unit, line.pricing_basis) and all(
        _catalog_value(line, name) in (None, getattr(old, name)) for name in CATALOG_FIELDS
    )


def _lost_its_product(line: Lines, old: Stored) -> bool:
    """A line quoted from a product that has since been deleted, sent back as it now reads."""
    return line.product_id is None and old.product_id is None and _same_sizes(line, old)


async def checked_line(
    db: AsyncSession, index: int, line: Lines, old: Stored | None, owner: bool = False
) -> dict[str, Any]:
    """The columns a quotation line and a bill line share, checked against the catalog and the
    unit rules. Weights and amounts are the caller's."""

    def bad(name: str, message: str) -> ApiError:
        return _invalid(f"items.{index}.{name}", message)

    sizes: dict[str, Any] = {name: _catalog_value(line, name) for name in CATALOG_FIELDS}
    size_label: str | None = None
    product_id, variant_id = line.product_id, line.variant_id
    if line.variant_id is not None and line.product_id is None:
        raise bad("product_id", "is required with variant_id")
    if old is not None and _unchanged_reference(line, old):
        if line.variant_id is not None:
            sizes = {name: getattr(old, name) for name in CATALOG_FIELDS}
            size_label = old.size_label
    elif old is not None and _lost_its_product(line, old):
        sizes = {name: getattr(old, name) for name in CATALOG_FIELDS}
        size_label = old.size_label
    elif line.product_id is not None:
        product = await db.get(Product, line.product_id)
        if product is None:
            if old is not None and old.product_id is None and _same_sizes(line, old):
                # The product was deleted after this line was quoted: keep the line as it is.
                sizes = {name: getattr(old, name) for name in CATALOG_FIELDS}
                size_label, product_id, variant_id = old.size_label, None, None
            else:
                raise bad("product_id", "Product not found")
        else:
            same_product = old is not None and old.product_id == line.product_id
            if not product.is_active and not same_product:
                raise bad("product_id", "Product is not active")
            if line.unit != product.selling_unit:
                raise bad("unit", "differs from the catalog")
            if line.pricing_basis != product.pricing_basis:
                raise bad("pricing_basis", "differs from the catalog")
            if line.variant_id is not None:
                variant = await db.get(ProductVariant, line.variant_id)
                if variant is None or variant.product_id != product.id:
                    raise bad("variant_id", "Size not found on this product")
                for name in CATALOG_FIELDS:
                    listed = getattr(variant, name)
                    if sizes[name] is not None and sizes[name] != listed:
                        raise bad(name, "differs from the catalog")
                    sizes[name] = listed
                size_label = variant.label

    if problem := rules.quantity_problem(line.unit, line.quantity):
        raise bad("quantity", problem)
    if line.unit == "length" and sizes["length_option"] is None:
        raise bad("length_option", "is required for pipes, rods and sections (12ft or 20ft)")
    if line.unit != "length" and sizes["length_option"] is not None:
        raise bad("length_option", "is only for products sold by length")
    if line.unit == "sheet" and product_id is None and size_label is None:
        for name in ("sheet_width_mm", "sheet_length_mm", "thickness_mm"):
            if sizes[name] is None:
                raise bad(name, "is required for sheets")
    if sizes["thickness_mm"] is not None and sizes["thickness_mm"] <= 0:
        raise bad("thickness_mm", "must be above zero")

    item_status = "approved"
    if product_id is None:
        if old is not None and old.product_id is None:
            item_status = old.item_status  # an added item stored earlier keeps what it was
        elif (
            old is not None
            and old.product_id is not None
            and (old.description, old.unit, old.pricing_basis)
            == (line.description, line.unit, line.pricing_basis)
            and await came_from_here(db, old.product_id)
        ):
            # The same added item sent back without its product: keep its product, no second one.
            product_id, item_status = old.product_id, old.item_status
        elif owner:  # the owner's new item goes into the catalogue at once (D62)
            product_id = await add_to_catalogue(
                db,
                {
                    "description": line.description,
                    "unit": line.unit,
                    "pricing_basis": line.pricing_basis,
                    "rate_paise": line.rate_paise,
                },
            )
        else:
            item_status = "pending"

    return {
        "id": line.id,
        "position": index + 1,
        "product_id": product_id,
        "variant_id": variant_id,
        "description": line.description,
        "size_label": size_label,
        "unit": line.unit,
        "quantity": Decimal(line.quantity),
        **sizes,
        "pricing_basis": line.pricing_basis,
        "rate_paise": line.rate_paise,
        "note": line.note,
        "item_status": item_status,
    }


async def _line_values(
    db: AsyncSession, index: int, line: schemas.LineIn, old: QuotationItem | None, owner: bool
) -> dict[str, Any]:
    """The column values of one quotation line."""

    def bad(name: str, message: str) -> ApiError:
        return _invalid(f"items.{index}.{name}", message)

    values = await checked_line(db, index, line, old, owner)
    grams = line.estimated_grams
    if line.pricing_basis == "per_unit":
        if grams is not None:
            raise bad("estimated_grams", "is only for lines priced per kg")
    elif line.unit == "kg":
        weight = rules.parse_kg_gm(line.quantity)
        if grams not in (None, weight):
            raise bad("estimated_grams", "differs from the quantity in kg; leave it out")
        grams = weight
    if grams is not None and grams > 10**9:
        raise bad("quantity", "is too large")
    amount = rules.line_amount(line.pricing_basis, values["quantity"], line.rate_paise, grams)
    if amount > rules.MAX_PAISE:
        raise bad("rate_paise", "the line amount is too large")
    return {
        **values,
        "estimated_grams": grams,
        "amount_paise": amount,
        # Quotations never carry an actual weight (D49), so every per-kg line is an estimate.
        "is_estimate": line.pricing_basis == "per_kg",
    }


async def _next_number(db: AsyncSession, now: datetime) -> str:
    year = rules.number_year(now)
    taken = await db.execute(
        insert(Counter)
        .values(series="quotation", period=year, next_value=2)
        .on_conflict_do_update(
            index_elements=[Counter.series, Counter.period],
            set_={"next_value": Counter.next_value + 1},
        )
        .returning(Counter.next_value)
    )
    return rules.document_number("quotation", year, taken.scalar_one() - 1)


async def _upsert_customer(db: AsyncSession, customer: schemas.CustomerIn) -> UUID:
    statement = insert(CustomerRow).values(
        name=customer.name, phone=customer.phone, town=customer.town, address=customer.address
    )
    found = await db.execute(
        statement.on_conflict_do_update(
            index_elements=[CustomerRow.phone],
            set_={
                "name": statement.excluded.name,
                "town": statement.excluded.town,
                "address": func.coalesce(statement.excluded.address, CustomerRow.address),
                "updated_at": func.now(),
            },
        ).returning(CustomerRow.id)
    )
    return found.scalar_one()


@endpoint(
    router,
    "PUT",
    "/quotations/{quotation_id}",
    perm="quotations.edit",
    errors=(409,),
    response_model=schemas.Quotation,
    operation_id="save_quotation",
    responses={201: {"model": schemas.Quotation, "description": "Created"}},
    real=True,
)
async def save_quotation(
    quotation_id: UUID,
    body: schemas.QuotationIn,
    request: Request,
    response: Response,
    db: Db,
) -> schemas.Quotation:
    """Create or update a quotation (idempotent by id, optimistic `version`).

    Saving what is already stored changes nothing. With the edit lock on (the default), confirmed
    and approved quotations are 409 `quotation_locked`; billed and cancelled ones always are.
    """
    # Serialises saves of one id, including two first saves of the same new quotation.
    await db.execute(
        select(func.pg_advisory_xact_lock(func.hashtextextended(str(quotation_id), 0)))
    )
    row = await _locked(db, quotation_id)
    if row is None and body.version is not None:
        raise _not_found()

    ids = [line.id for line in body.items]
    if len(set(ids)) != len(ids):
        raise _invalid("items", "two lines have the same id")
    if ids:
        elsewhere = await db.scalar(
            select(QuotationItem.id)
            .where(QuotationItem.id.in_(ids), QuotationItem.quotation_id != quotation_id)
            .limit(1)
        )
        if elsewhere is not None:
            raise _invalid(f"items.{ids.index(elsewhere)}.id", "is used by another quotation")

    stored = await _items(db, quotation_id) if row else []
    old = {item.id: item for item in stored}
    owner = current_user(request).role == "owner"
    lines = [
        await _line_values(db, i, line, old.get(line.id), owner)
        for i, line in enumerate(body.items)
    ]
    amounts = [line["amount_paise"] for line in lines]
    if sum(amounts) > rules.MAX_PAISE:
        raise _invalid("items", "the total is too large")
    if body.discount_paise > sum(amounts):
        raise _invalid("discount_paise", "is more than the subtotal")
    subtotal, off, total = rules.totals(amounts, body.discount_paise, body.round_off)
    if total > rules.MAX_PAISE:
        raise _invalid("items", "the total is too large")

    header: dict[str, Any] = {
        "customer_name": body.customer.name,
        "customer_phone": body.customer.phone,
        "customer_town": body.customer.town,
        "customer_address": body.customer.address,
        "discount_paise": body.discount_paise,
        "round_off": body.round_off,
        "notes": body.notes,
        "internal_notes": body.internal_notes,
    }
    before: dict[str, Any] | None = None
    if row is not None:
        same_header = all(getattr(row, name) == header[name] for name in HEADER_FIELDS)
        same_lines = len(stored) == len(lines) and all(
            all(getattr(item, name) == value for name, value in line.items())
            for item, line in zip(stored, lines, strict=True)
        )
        if same_header and same_lines:
            return await quotation_out(db, row)
        if _is_locked(row, await live_bill(db, quotation_id) is not None):
            raise ApiError(
                409,
                "quotation_locked",
                "This quotation cannot be changed",
                {"status": row.status},
            )
        if row.status == "approved":
            # An approved quotation stays approved when edited (D15), so it must still pass what
            # confirm checked: at least one line, every line priced. Bills are made from it (A5).
            if not lines:
                raise _invalid("items", "an approved quotation needs at least one line")
            for i, line in enumerate(lines):
                if line["rate_paise"] == 0:
                    raise _invalid(
                        f"items.{i}.rate_paise", "must be above zero on an approved quotation"
                    )
        if body.version != row.version:
            server = (await quotation_out(db, row)).model_dump(mode="json")
            raise ApiError(
                409,
                "version_conflict",
                "Quotation changed on another device",
                {"server": server},
            )
        before = (await quotation_out(db, row)).model_dump(mode="json")

    now = clock()
    header.update(
        customer_id=await _upsert_customer(db, body.customer),
        subtotal_paise=subtotal,
        round_off_paise=off,
        total_paise=total,
        has_estimates=any(line["is_estimate"] for line in lines),
    )
    kind = "created"
    if row is None:
        row = QuotationRow(
            id=quotation_id,
            number=await _next_number(db, now),
            status="draft",
            version=1,
            revision=0,
            salesperson_id=current_user(request).id,
            locked=get_settings().quotation_edit_lock,
            locks_by_default=get_settings().quotation_edit_lock,
            quoted_at=now,
            client_created_at=body.client_created_at,
            **header,
        )
        db.add(row)
        response.status_code = 201
    else:
        for name, value in header.items():
            setattr(row, name, value)
        kind = "edited"
        if row.status == "confirmed":
            row.status, row.confirmed_at = "draft", None
        elif row.status == "approved":
            row.revision += 1
            kind = "revised"
        row.version += 1
        row.edited, row.edited_at, row.edited_by = True, now, current_user(request).id

    try:
        await db.flush()
        await db.execute(delete(QuotationItem).where(QuotationItem.quotation_id == quotation_id))
        for item in stored:
            db.expunge(item)
        db.add_all(QuotationItem(quotation_id=quotation_id, **line) for line in lines)
        await db.flush()
    except IntegrityError:
        # A line id taken by another save a moment ago, or a catalog row deleted meanwhile.
        await db.rollback()
        raise _invalid("items", "could not be saved; reload and try again") from None
    result = await quotation_out(db, row)
    payload: dict[str, Any] = {"after": result.model_dump(mode="json")}
    if before is not None:
        payload["before"] = before
    _log(db, quotation_id, request, kind, payload)
    await db.commit()
    return result


# ---- confirm, approve, cancel -------------------------------------------------------------------


async def _for_transition(db: AsyncSession, quotation_id: UUID, to: str) -> QuotationRow:
    row = await _locked(db, quotation_id)
    if row is None:
        raise _not_found()
    if to not in rules.TRANSITIONS[row.status]:
        raise _refused_transition(row.status, to)
    return row


def _refused_transition(current: str, to: str, reason: str | None = None) -> ApiError:
    details = {"from": current, "to": to}
    if reason:
        details["reason"] = reason
    return ApiError(
        409, "invalid_transition", f"A {current} quotation cannot become {to} now", details
    )


async def _move(
    db: AsyncSession,
    row: QuotationRow,
    request: Request,
    to: str,
    extra: dict[str, Any] | None = None,
) -> schemas.Quotation:
    came_from = row.status
    row.status = to
    if to in ("confirmed", "approved"):
        row.locked = row.locks_by_default
    row.version += 1
    _log(db, row.id, request, to, {"from": came_from, "to": to, **(extra or {})})
    await db.flush()
    result = await quotation_out(db, row)
    await db.commit()
    return result


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/confirm",
    perm="quotations.edit",
    errors=(409,),
    response_model=schemas.Quotation,
    operation_id="confirm_quotation",
    real=True,
)
async def confirm_quotation(quotation_id: UUID, request: Request, db: Db) -> schemas.Quotation:
    """draft to confirmed (after the customer has seen it). Needs priced lines."""
    row = await _for_transition(db, quotation_id, "confirmed")
    items = await _items(db, quotation_id)
    if not items:
        raise _refused_transition(row.status, "confirmed", "no_lines")
    if any(item.rate_paise == 0 for item in items):
        raise _refused_transition(row.status, "confirmed", "unpriced_lines")
    row.confirmed_at = clock()
    return await _move(db, row, request, "confirmed")


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/approve",
    perm="quotations.approve",
    errors=(409,),
    response_model=schemas.Quotation,
    operation_id="approve_quotation",
    real=True,
)
async def approve_quotation(quotation_id: UUID, request: Request, db: Db) -> schemas.Quotation:
    """confirmed to approved (the green tick, D35)."""
    row = await _for_transition(db, quotation_id, "approved")
    row.approved_at = clock()
    row.approved_by = current_user(request).id
    return await _move(db, row, request, "approved")


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/items/{item_id}/approve",
    perm="items.approve",
    response_model=schemas.Quotation,
    operation_id="approve_quotation_item",
    real=True,
)
async def approve_quotation_item(quotation_id: UUID, item_id: UUID, db: Db) -> schemas.Quotation:
    """Owner approves a pending line: it joins the catalogue and loses its star (D62)."""
    row = await _locked(db, quotation_id)
    if row is None:
        raise _not_found()
    item = await db.scalar(
        select(QuotationItem).where(
            QuotationItem.id == item_id, QuotationItem.quotation_id == quotation_id
        )
    )
    if item is None:
        raise _not_found("Item")
    await approve_line(db, item)
    await db.flush()
    result = await quotation_out(db, row)
    await db.commit()
    return result


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/cancel",
    perm="quotations.edit",
    conditional=("quotations.cancel_approved",),
    errors=(409,),
    response_model=schemas.Quotation,
    operation_id="cancel_quotation",
    real=True,
)
async def cancel_quotation(
    quotation_id: UUID,
    request: Request,
    db: Db,
    body: schemas.CancelRequest | None = None,
) -> schemas.Quotation:
    """Cancel. Approved quotations need `quotations.cancel_approved` (owner) and no bill."""
    row = await _locked(db, quotation_id)
    if row is None:
        raise _not_found()
    if row.status == "approved" and not has_permission(
        current_user(request).role, "quotations.cancel_approved"
    ):
        raise ApiError(
            403,
            "forbidden_role",
            "Only the owner can cancel an approved quotation",
            {"permission": "quotations.cancel_approved"},
        )
    if row.status == "billed" or await live_bill(db, quotation_id) is not None:
        raise ApiError(409, "quotation_locked", "This quotation has a bill", {"status": row.status})
    if "cancelled" not in rules.TRANSITIONS[row.status]:
        raise _refused_transition(row.status, "cancelled")
    row.cancelled_at = clock()
    return await _move(db, row, request, "cancelled", {"reason": body.reason if body else None})


@endpoint(
    router,
    "POST",
    "/quotations/{quotation_id}/lock",
    perm="quotations.edit",
    errors=(409,),
    response_model=schemas.Quotation,
    operation_id="lock_quotation",
    real=True,
)
async def lock_quotation(
    quotation_id: UUID, body: schemas.LockRequest, request: Request, db: Db
) -> schemas.Quotation:
    """Lock or unlock a confirmed or approved quotation. Confirming and approving lock it again."""
    row = await _locked(db, quotation_id)
    if row is None:
        raise _not_found()
    if row.status in ("billed", "cancelled") or await live_bill(db, quotation_id) is not None:
        raise ApiError(
            409, "quotation_locked", "This quotation cannot be changed", {"status": row.status}
        )
    if row.status == "draft":
        raise _refused_transition(row.status, "locked" if body.locked else "unlocked")
    if row.locked != body.locked:
        row.locked = body.locked
        row.version += 1
        kind = "locked" if body.locked else "unlocked"
        _log(db, row.id, request, kind, {"locked": body.locked, "status": row.status})
        await db.flush()
    result = await quotation_out(db, row)
    await db.commit()
    return result


# ---- PDF ----------------------------------------------------------------------------------------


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
    real=True,
)
async def get_quotation_pdf(quotation_id: UUID, request: Request, db: Db) -> Response:
    """The quotation PDF, from `confirmed` onward, made from the stored values."""
    row = await _shared(db, quotation_id)
    if row.status not in ("confirmed", "approved", "billed"):
        raise ApiError(
            409, "pdf_not_available", "The PDF is available once the quotation is confirmed"
        )
    quotation = await quotation_out(db, row)
    company = with_switches(await settings_row(db))
    pdf = await run_in_threadpool(render_quotation, quotation, company)
    _log(db, quotation_id, request, "pdf_generated", {"version": quotation.version})
    await db.commit()
    name = f"Quotation-{(quotation.number or 'draft').replace('/', '-')}.pdf"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
