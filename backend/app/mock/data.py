"""Fixed placeholder data for the mock API (milestone A0).

Everything here is synthetic and labelled sample: products come from the P0 SAMPLE catalog
(`backend/scripts/data/sample_catalog.json`), customers use `@example.test` and fake phone numbers,
and every mock response carries `X-Data-Source: mock-sample`. The owner's real item list replaces
the catalog later (D38). Line amounts follow docs/BUSINESS_RULES.md section 2 (half up to the
paisa, once per line); the real rules arrive in A4.
"""

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID, uuid5

from app.mock.auth import MOCK_NS, ROLES, user_id
from app.schemas.bills import Bill, BillLine, BillSummary
from app.schemas.catalog import (
    Category,
    Product,
    ProductSummary,
    PublicCatalog,
    PublicCategory,
    PublicProduct,
    PublicVariant,
    Variant,
)
from app.schemas.common import Ref
from app.schemas.misc import (
    DashboardCounts,
    Enquiry,
    EnquiryItem,
    ItemQuantityRow,
    ReportBillRow,
    ReportBills,
    ReportItems,
    ReportRange,
    ReportSummary,
    SalespersonSummary,
    Settings,
    SummaryPeriod,
    User,
)
from app.schemas.quotations import (
    Customer,
    CustomerSnapshot,
    Line,
    Quotation,
    QuotationEvent,
    QuotationSummary,
)
from app.seed_catalog import SeedProduct, load_catalog

SAMPLE_NOTICE = (
    "SAMPLE placeholder data: not Lakshmi Enterprises' real items, customers or prices. "
    "The owner's item list replaces the catalog (D38)."
)


def uid(kind: str, key: str) -> UUID:
    return uuid5(MOCK_NS, f"{kind}:{key}")


def ts(day: int, hour: int = 10) -> datetime:
    return datetime(2026, 12, day, hour, 0, tzinfo=UTC)


def half_up(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def mm(value: float | None) -> str | None:
    if value is None:
        return None
    text = format(Decimal(str(value)).quantize(Decimal("0.01")).normalize(), "f")
    return text


# ---- catalog (from the P0 sample catalog) ----------------------------------------------------
_SEED = load_catalog()
CATEGORIES: list[Category] = [
    Category(
        id=uid("category", c.slug),
        parent_id=None,
        name=c.name,
        slug=c.slug,
        description=c.description,
        sort_order=c.sort_order,
        is_published=c.is_published,
        edited=False,
        edited_at=None,
        edited_by=None,
    )
    for c in _SEED.categories
]
_CATEGORY_BY_SLUG = {c.slug: c for c in CATEGORIES}


def _product(p: SeedProduct) -> Product:
    pid = uid("product", p.slug)
    variants = [
        Variant(
            id=uid("variant", f"{p.slug}:{v.label}"),
            label=v.label,
            size_mm=mm(v.size_mm),
            thickness_mm=mm(v.thickness_mm),
            length_option=v.length_option,
            sheet_width_mm=v.sheet_width_mm,
            sheet_length_mm=v.sheet_length_mm,
            default_rate_paise=v.default_rate_paise,
            approx_grams_per_unit=v.approx_grams_per_unit,
            sort_order=v.sort_order,
            edited=False,
            edited_at=None,
            edited_by=None,
        )
        for v in p.variants
    ]
    return Product(
        id=pid,
        category_id=_CATEGORY_BY_SLUG[p.category].id,
        name=p.name,
        slug=p.slug,
        grade=p.grade,
        finish=p.finish,
        selling_unit=p.selling_unit,
        pricing_basis=p.pricing_basis,
        default_rate_paise=p.default_rate_paise,
        is_published=p.is_published,
        is_active=True,
        edited=False,
        edited_at=None,
        edited_by=None,
        variant_count=len(variants),
        description=p.description,
        specs=dict(p.specs),
        variants=variants,
    )


PRODUCTS: dict[UUID, Product] = {pr.id: pr for pr in (_product(p) for p in _SEED.products)}
# One unpublished product so the public routes can show a 404 for it.
_UNPUBLISHED = _product(_SEED.products[0]).model_copy(
    update={
        "id": uid("product", "sample-unpublished-product"),
        "name": "SAMPLE Unpublished Product",
        "slug": "sample-unpublished-product",
        "is_published": False,
    }
)
PRODUCTS[_UNPUBLISHED.id] = _UNPUBLISHED
PRODUCT_BY_SLUG: dict[str, Product] = {p.slug: p for p in PRODUCTS.values()}


def product_summary(p: Product) -> ProductSummary:
    return ProductSummary(**p.model_dump(exclude={"description", "specs", "variants"}))


def public_catalog() -> PublicCatalog:
    """Published categories and products only, never a rate or price."""
    cats: list[PublicCategory] = []
    for c in CATEGORIES:
        if not c.is_published:
            continue
        products = [
            public_product(p) for p in PRODUCTS.values() if p.category_id == c.id and p.is_published
        ]
        cats.append(
            PublicCategory(
                slug=c.slug,
                name=c.name,
                description=c.description,
                sort_order=c.sort_order,
                products=products,
            )
        )
    return PublicCatalog(categories=cats)


def public_product(p: Product) -> PublicProduct:
    cat = next(c for c in CATEGORIES if c.id == p.category_id)
    return PublicProduct(
        slug=p.slug,
        name=p.name,
        description=p.description,
        category_slug=cat.slug,
        grade=p.grade,
        finish=p.finish,
        selling_unit=p.selling_unit,
        variants=[
            PublicVariant(
                label=v.label,
                size_mm=v.size_mm,
                thickness_mm=v.thickness_mm,
                length_option=v.length_option,
            )
            for v in p.variants
        ],
    )


# ---- people ----------------------------------------------------------------------------------
CUSTOMERS: list[Customer] = [
    Customer(
        id=uid("customer", str(i)),
        name=name,
        phone=f"+91987650{i:04d}",
        town="Mysuru",
        address=None,
        notes=None,
    )
    for i, name in (
        (1, "Sample Customer One"),
        (2, "Sample Customer Two"),
        (3, "Sample Customer Three"),
    )
]
CUSTOMER_BY_ID = {c.id: c for c in CUSTOMERS}

_ROLE_NAME = {
    "owner": "Sample Owner",
    "sales": "Sample Sales",
    "office": "Sample Office",
    "accountant": "Sample Accountant",
}
USERS: list[User] = [
    User(
        id=user_id(role),
        email=f"{role}@example.test",
        full_name=_ROLE_NAME[role],
        phone="+919876500100",
        role=role,
        is_active=True,
        last_login_at=ts(7, 9),
        must_change_password=False,
    )
    for role in ROLES
]
SALES_REF = Ref(id=user_id("sales"), name=_ROLE_NAME["sales"])
OWNER_REF = Ref(id=user_id("owner"), name=_ROLE_NAME["owner"])


def snapshot(c: Customer) -> CustomerSnapshot:
    return CustomerSnapshot(
        customer_id=c.id, name=c.name, phone=c.phone, town=c.town, address=c.address
    )


# ---- quotations ------------------------------------------------------------------------------
def _pick(slug: str, variant_index: int) -> tuple[Product, Variant]:
    p = PRODUCT_BY_SLUG[slug]
    return p, p.variants[variant_index]


def _line(key: str, position: int, slug: str, variant_index: int, quantity: str) -> Line:
    """One line with the amount computed as in BUSINESS_RULES section 2."""
    p, v = _pick(slug, variant_index)
    rate = v.default_rate_paise if v.default_rate_paise is not None else p.default_rate_paise
    assert rate is not None
    est_grams: int | None = None
    if p.pricing_basis == "per_kg":
        if p.selling_unit == "kg":
            est_grams = half_up(Decimal(quantity) * 1000)
        else:
            assert v.approx_grams_per_unit is not None
            est_grams = int(quantity) * v.approx_grams_per_unit
        amount = half_up(Decimal(est_grams) * rate / 1000)
    else:
        amount = half_up(Decimal(quantity) * rate)
    return Line(
        id=uid("line", f"{key}:{position}"),
        position=position,
        product_id=p.id,
        variant_id=v.id,
        description=f"{p.name} {v.label}",
        size_label=v.label,
        unit=p.selling_unit,
        quantity=quantity,
        length_option=v.length_option,
        sheet_width_mm=v.sheet_width_mm,
        sheet_length_mm=v.sheet_length_mm,
        thickness_mm=v.thickness_mm,
        pricing_basis=p.pricing_basis,
        rate_paise=rate,
        estimated_grams=est_grams,
        amount_paise=amount,
        is_estimate=p.pricing_basis == "per_kg",
        note=None,
    )


def _lines(key: str) -> list[Line]:
    return [
        _line(key, 1, "ss-304-elbow-90", 0, "24"),
        _line(key, 2, "ss-304-round-pipe-mirror", 1, "10"),
        _line(key, 3, "ss-304-pvd-gold-sheet", 0, "5"),
    ]


def totals(lines: list[Line], discount: int, round_off: bool) -> tuple[int, int, int]:
    """subtotal, round_off_paise, total (to the nearest rupee when round off is on)."""
    subtotal = sum(line.amount_paise for line in lines)
    base = subtotal - discount
    off = 0
    if round_off:
        rest = base % 100
        off = -rest if rest < 50 else 100 - rest
    return subtotal, off, base + off


def _quotation(
    key: str,
    number: str,
    status: str,
    customer: Customer,
    *,
    version: int,
    revision: int = 0,
    discount: int = 0,
    round_off: bool = False,
    confirmed: datetime | None = None,
    approved: datetime | None = None,
    billed: datetime | None = None,
    cancelled: datetime | None = None,
    bill_id: UUID | None = None,
    expires_in_days: int | None = None,
    quoted_day: int = 3,
) -> Quotation:
    lines = _lines(key)
    subtotal, off, total = totals(lines, discount, round_off)
    return Quotation(
        id=uid("quotation", key),
        number=number,
        revision=revision,
        version=version,
        status=status,
        locked=status != "draft",
        customer=snapshot(customer),
        salesperson=SALES_REF,
        items=lines,
        subtotal_paise=subtotal,
        discount_paise=discount,
        round_off_paise=off,
        total_paise=total,
        has_estimates=any(line.is_estimate for line in lines),
        notes="SAMPLE quotation (mock data)",
        internal_notes=None,
        enquiry_id=None,
        quoted_at=ts(quoted_day),
        confirmed_at=confirmed,
        approved_at=approved,
        approved_by=SALES_REF if approved else None,
        billed_at=billed,
        cancelled_at=cancelled,
        expires_in_days=expires_in_days,
        bill_id=bill_id,
        can_make_bill=status == "approved" and bill_id is None,
        edited=False,
        edited_at=None,
        edited_by=None,
    )


Q_DRAFT = _quotation(
    "draft", "LE/QTN/2026/001", "draft", CUSTOMERS[0], version=1, expires_in_days=11
)
Q_CONFIRMED = _quotation(
    "confirmed", "LE/QTN/2026/002", "confirmed", CUSTOMERS[1], version=2, confirmed=ts(4),
    discount=50000, round_off=True, expires_in_days=9, quoted_day=4,
)  # fmt: skip
Q_APPROVED = _quotation(
    "approved", "LE/QTN/2026/003", "approved", CUSTOMERS[0], version=3, confirmed=ts(4),
    approved=ts(5), expires_in_days=None, quoted_day=4,
)  # fmt: skip
Q_BILLED = _quotation(
    "billed", "LE/QTN/2026/004", "billed", CUSTOMERS[2], version=4, confirmed=ts(2),
    approved=ts(3), billed=ts(5, 15), bill_id=uid("bill", "issued"), quoted_day=2,
)  # fmt: skip
Q_CANCELLED = _quotation(
    "cancelled", "LE/QTN/2026/005", "cancelled", CUSTOMERS[1], version=2, cancelled=ts(6),
    expires_in_days=8, quoted_day=5,
)  # fmt: skip
QUOTATIONS: dict[UUID, Quotation] = {
    q.id: q for q in (Q_DRAFT, Q_CONFIRMED, Q_APPROVED, Q_BILLED, Q_CANCELLED)
}


def quotation_summary(q: Quotation) -> QuotationSummary:
    return QuotationSummary(
        id=q.id,
        number=q.number,
        status=q.status,
        customer_name=q.customer.name,
        customer_phone=q.customer.phone,
        customer_town=q.customer.town,
        total_paise=q.total_paise,
        has_estimates=q.has_estimates,
        salesperson_name=q.salesperson.name,
        quoted_at=q.quoted_at,
        approved_at=q.approved_at,
        bill_number=None,
        edited=q.edited,
        edited_at=q.edited_at,
        edited_by=q.edited_by,
        expires_in_days=q.expires_in_days,
    )


def quotation_events(q: Quotation) -> list[QuotationEvent]:
    steps: list[tuple[str, datetime | None]] = [
        ("created", q.quoted_at),
        ("confirmed", q.confirmed_at),
        ("approved", q.approved_at),
        ("billed", q.billed_at),
        ("cancelled", q.cancelled_at),
    ]
    return [
        QuotationEvent(
            id=uid("event", f"{q.id}:{kind}"),
            type=kind,
            actor=SALES_REF,
            created_at=when,
            payload={"status": kind},
        )
        for kind, when in steps
        if when is not None
    ]


# ---- bills -----------------------------------------------------------------------------------
def _bill_lines(key: str, *, weighed: bool) -> list[BillLine]:
    out: list[BillLine] = []
    for line in _lines(key):
        actual = None
        amount = line.amount_paise
        if line.pricing_basis == "per_kg":
            if weighed and line.estimated_grams is not None:
                actual = line.estimated_grams - 150  # weighed a little under the estimate
                amount = half_up(Decimal(actual) * line.rate_paise / 1000)
            else:
                amount = 0
        out.append(
            BillLine(
                **line.model_dump(exclude={"estimated_grams", "amount_paise", "is_estimate"}),
                actual_grams=actual,
                amount_paise=amount,
            )
        )
    return out


def _bill(
    key: str,
    status: str,
    *,
    quotation: Quotation | None,
    number: str | None,
    weighed: bool,
    customer: Customer,
    version: int,
    issued: bool = False,
    cancelled: bool = False,
) -> Bill:
    lines = _bill_lines(key, weighed=weighed)
    subtotal = sum(line.amount_paise for line in lines)
    return Bill(
        id=uid("bill", key),
        quotation_id=quotation.id if quotation else None,
        quotation_number=quotation.number if quotation else None,
        number=number,
        status=status,
        version=version,
        customer=snapshot(customer),
        items=lines,
        subtotal_paise=subtotal,
        discount_paise=0,
        round_off_paise=0,
        total_paise=subtotal,
        checked_confirmed=issued,
        created_by=SALES_REF,
        created_at=ts(5, 11),
        issued_at=ts(5, 15) if issued else None,
        issued_by=SALES_REF if issued else None,
        cancelled_at=ts(6, 12) if cancelled else None,
        cancel_reason="SAMPLE: wrong customer" if cancelled else None,
        has_pdf=issued or cancelled,
    )


B_ISSUED = _bill(
    "issued", "issued", quotation=Q_BILLED, number="LE/B/0001", weighed=True,
    customer=CUSTOMERS[2], version=2, issued=True,
)  # fmt: skip
B_CANCELLED = _bill(
    "cancelled", "cancelled", quotation=None, number="LE/B/0002", weighed=True,
    customer=CUSTOMERS[0], version=3, issued=True, cancelled=True,
)  # fmt: skip
B_READY = _bill(  # a direct bill draft that can be issued
    "draft-ready", "draft", quotation=None, number=None, weighed=True,
    customer=CUSTOMERS[1], version=2,
)  # fmt: skip
B_UNWEIGHED = _bill(  # a draft with unweighed per-kg lines: issuing gives 409 weights_missing
    "draft-unweighed", "draft", quotation=None, number=None, weighed=False, customer=CUSTOMERS[0],
    version=1,
)  # fmt: skip
BILLS: dict[UUID, Bill] = {b.id: b for b in (B_ISSUED, B_CANCELLED, B_READY, B_UNWEIGHED)}


def bill_from_quotation(q: Quotation) -> Bill:
    """The draft that "Make bill" creates: a copy of the quotation's lines, no weights yet."""
    base = _bill(
        f"from-{q.id}", "draft", quotation=q, number=None, weighed=False,
        customer=CUSTOMER_BY_ID[q.customer.customer_id] if q.customer.customer_id else CUSTOMERS[0],
        version=1,
    )  # fmt: skip
    return base


def bill_summary(b: Bill) -> BillSummary:
    return BillSummary(
        id=b.id,
        number=b.number,
        quotation_number=b.quotation_number,
        status=b.status,
        source="quotation" if b.quotation_id else "direct",
        customer_name=b.customer.name,
        customer_phone=b.customer.phone,
        customer_town=b.customer.town,
        total_paise=b.total_paise,
        created_at=b.created_at,
        issued_at=b.issued_at,
    )


# ---- enquiries, settings, dashboard, reports -------------------------------------------------
ENQUIRIES: dict[UUID, Enquiry] = {
    e.id: e
    for e in (
        Enquiry(
            id=uid("enquiry", "new"),
            name="Sample Enquirer",
            phone="+919876501111",
            town="Mysuru",
            email=None,
            message="SAMPLE enquiry: need a quote for railing pillars.",
            status="new",
            assigned_to=None,
            staff_notes=None,
            quotation_id=None,
            read_at=None,
            created_at=ts(7, 8),
            items=[
                EnquiryItem(
                    id=uid("enquiry-item", "new:1"),
                    product_id=PRODUCT_BY_SLUG["ss-304-elbow-90"].id,
                    text="SS 304 Elbow 90",
                    quantity_note="about 20",
                )
            ],
        ),
        Enquiry(
            id=uid("enquiry", "converted"),
            name="Sample Enquirer Two",
            phone="+919876502222",
            town="Mandya",
            email=None,
            message=None,
            status="converted",
            assigned_to=user_id("sales"),
            staff_notes="SAMPLE: called back",
            quotation_id=Q_DRAFT.id,
            read_at=ts(6, 10),
            created_at=ts(6, 9),
            items=[],
        ),
    )
}

SETTINGS = Settings(
    company_name="Lakshmi Enterprises",
    address="SAMPLE address, Mysuru",
    phones=["+919876500100"],
    quotation_terms="SAMPLE terms: rates are valid for 15 days.",
    bill_terms="SAMPLE terms: thank you for your business.",
    auto_delete_days=15,
    show_company_name=True,
    show_address=True,
    show_phone=True,
    show_email=True,
    logo_url=None,
)

DASHBOARD = DashboardCounts(
    drafts=1, confirmed=1, approved_to_bill=1, bill_drafts=2, new_enquiries=1, expiring_soon=0
)

RANGE = ReportRange(from_date=date(2026, 12, 1), to_date=date(2026, 12, 7), preset="this_week")
REPORT_SUMMARY = ReportSummary(
    range=RANGE,
    quotations_made=5,
    quotations_confirmed=4,
    quotations_approved=2,
    quotations_unapproved=2,
    bills_issued=1,
    bills_total_paise=B_ISSUED.total_paise,
    bills_from_quotation=1,
    bills_direct=0,
    bills_cancelled=1,
    average_bill_paise=B_ISSUED.total_paise,
    by_salesperson=[
        SalespersonSummary(
            salesperson=SALES_REF.name,
            quotations_made=5,
            quotations_confirmed=4,
            quotations_approved=2,
            bills_issued=1,
            bills_total_paise=B_ISSUED.total_paise,
        )
    ],
    by_period=[
        SummaryPeriod(
            period_start=date(2026, 12, 5),
            quotations_made=2,
            bills_issued=1,
            bills_total_paise=B_ISSUED.total_paise,
        )
    ],
)
REPORT_ITEMS = ReportItems(
    range=RANGE,
    rows=[
        ItemQuantityRow(
            product_id=ln.product_id,
            description=ln.description,
            unit=ln.unit,
            quantity=ln.quantity,
            weight_grams=ln.actual_grams,
            amount_paise=ln.amount_paise,
        )
        for ln in B_ISSUED.items
    ],
    total_amount_paise=B_ISSUED.total_paise,
)


def _report_row(b: Bill) -> ReportBillRow:
    assert b.number is not None and b.issued_at is not None
    return ReportBillRow(
        bill_id=b.id,
        number=b.number,
        issued_at=b.issued_at,
        customer_name=b.customer.name,
        town=b.customer.town,
        salesperson=SALES_REF.name,
        source="quotation" if b.quotation_id else "direct",
        line_count=len(b.items),
        total_paise=b.total_paise,
    )


REPORT_BILLS = ReportBills(
    page=1,
    page_size=25,
    total=1,
    range=RANGE,
    items=[_report_row(B_ISSUED)],
    cancelled=[_report_row(B_CANCELLED)],
)


def page(items: list[Any], page_no: int, page_size: int) -> tuple[list[Any], int]:
    start = (page_no - 1) * page_size
    return items[start : start + page_size], len(items)
