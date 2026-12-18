"""customers, quotations, quotation_items and counters (docs/DATABASE.md)."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.catalog import EDITED_CHECK, length_option, pricing_basis, selling_unit

QUOTATION_STATUSES = ("draft", "confirmed", "approved", "billed", "cancelled")
TOTAL_CHECK = "total_paise = subtotal_paise - discount_paise + round_off_paise"
APPROVED_CHECK = "status not in ('approved', 'billed') or approved_at is not null"

quotation_status = ENUM(*QUOTATION_STATUSES, name="quotation_status", create_type=False)


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


def _time(**kwargs: object) -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), **kwargs)  # type: ignore[arg-type]


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text, unique=True)
    town: Mapped[str] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _time()
    updated_at: Mapped[datetime] = _time(onupdate=func.now())


class Counter(Base):
    """Next document number per series and calendar year; the row is locked while allocating."""

    __tablename__ = "counters"

    series: Mapped[str] = mapped_column(Text, primary_key=True)
    period: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    next_value: Mapped[int] = mapped_column(Integer)


class Quotation(Base):
    __tablename__ = "quotations"
    __table_args__ = (
        CheckConstraint(TOTAL_CHECK, name="total_consistent"),
        CheckConstraint(APPROVED_CHECK, name="approved_has_time"),
        CheckConstraint(EDITED_CHECK, name="edited_consistent"),
        Index("ix_quotations_quoted_at", "quoted_at"),
        Index("ix_quotations_customer_id", "customer_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    number: Mapped[str] = mapped_column(Text, unique=True)
    revision: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    # Snapshot of the customer as saved.
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    customer_name: Mapped[str] = mapped_column(Text)
    customer_phone: Mapped[str] = mapped_column(Text)
    customer_town: Mapped[str] = mapped_column(Text)
    customer_address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(quotation_status, default="draft")
    salesperson_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    subtotal_paise: Mapped[int] = mapped_column(BigInteger)
    discount_paise: Mapped[int] = mapped_column(BigInteger)
    round_off: Mapped[bool] = mapped_column(Boolean)
    round_off_paise: Mapped[int] = mapped_column(BigInteger)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    has_estimates: Mapped[bool] = mapped_column(Boolean)
    notes: Mapped[str | None] = mapped_column(Text)
    internal_notes: Mapped[str | None] = mapped_column(Text)
    # Whether it refuses edits once confirmed or approved; `locks_by_default` is what confirming and
    # approving set it back to (QUOTATION_EDIT_LOCK when the quotation was made).
    locked: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    locks_by_default: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )
    quoted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    billed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    client_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    edited: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    edited_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = _time()
    updated_at: Mapped[datetime] = _time(onupdate=func.now())


class QuotationItem(Base):
    """One line. Quotations carry only an estimated weight; actual weights live on bills (D49)."""

    __tablename__ = "quotation_items"
    __table_args__ = (
        Index("ix_quotation_items_quotation_id", "quotation_id", "position"),
        CheckConstraint("item_status in ('approved', 'pending')", name="item_status"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    quotation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("quotations.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL")
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("product_variants.id", ondelete="SET NULL")
    )
    description: Mapped[str] = mapped_column(Text)
    size_label: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(selling_unit)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    length_option: Mapped[str | None] = mapped_column(length_option)
    sheet_width_mm: Mapped[int | None] = mapped_column(Integer)
    sheet_length_mm: Mapped[int | None] = mapped_column(Integer)
    thickness_mm: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    pricing_basis: Mapped[str] = mapped_column(pricing_basis)
    rate_paise: Mapped[int] = mapped_column(BigInteger)
    estimated_grams: Mapped[int | None] = mapped_column(Integer)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    is_estimate: Mapped[bool] = mapped_column(Boolean)
    note: Mapped[str | None] = mapped_column(Text)
    # "pending": added by sales or office, not yet in the catalogue; prints a star (D62).
    item_status: Mapped[str] = mapped_column(
        Text, default="approved", server_default=text("'approved'")
    )
