"""bills, bill_items and bill_events (docs/DATABASE.md)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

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
from sqlalchemy.dialects.postgresql import ENUM, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.catalog import length_option, pricing_basis, selling_unit

BILL_STATUSES = ("draft", "issued", "cancelled")
BILL_EVENT_TYPES = ("created", "edited", "weights_entered", "issued", "cancelled", "discarded")
# A discount may exceed the subtotal only while weights are missing; the total is then 0.
BILL_TOTAL_CHECK = "total_paise = greatest(subtotal_paise - discount_paise, 0) + round_off_paise"
ISSUED_CHECK = (
    "status = 'draft' or (number is not null and snapshot is not null "
    "and pdf_key is not null and issued_at is not null)"
)
LIVE_BILL = "status in ('draft', 'issued')"

bill_status = ENUM(*BILL_STATUSES, name="bill_status", create_type=False)
bill_event_type = ENUM(*BILL_EVENT_TYPES, name="bill_event_type", create_type=False)


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


def _user(nullable: bool = True) -> Mapped[Any]:
    return mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=nullable)


class Bill(Base):
    __tablename__ = "bills"
    __table_args__ = (
        CheckConstraint(BILL_TOTAL_CHECK, name="total_consistent"),
        CheckConstraint(ISSUED_CHECK, name="issued_is_frozen"),
        Index(
            "uq_bills_live_quotation",
            "quotation_id",
            unique=True,
            postgresql_where=text(LIVE_BILL),
        ),
        Index("ix_bills_created_at", "created_at"),
        Index("ix_bills_customer_id", "customer_id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    quotation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("quotations.id", ondelete="RESTRICT")
    )
    number: Mapped[str | None] = mapped_column(Text, unique=True)
    status: Mapped[str] = mapped_column(bill_status, default="draft")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    customer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    customer_name: Mapped[str] = mapped_column(Text)
    customer_phone: Mapped[str] = mapped_column(Text)
    customer_town: Mapped[str] = mapped_column(Text)
    customer_address: Mapped[str | None] = mapped_column(Text)
    subtotal_paise: Mapped[int] = mapped_column(BigInteger)
    discount_paise: Mapped[int] = mapped_column(BigInteger)
    round_off: Mapped[bool] = mapped_column(Boolean)
    round_off_paise: Mapped[int] = mapped_column(BigInteger)
    total_paise: Mapped[int] = mapped_column(BigInteger)
    created_by: Mapped[uuid.UUID] = _user(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    checked_confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    issued_by: Mapped[uuid.UUID | None] = _user()
    # Frozen at issue; the PDF is made from this and nothing else.
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    pdf_key: Mapped[str | None] = mapped_column(Text)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by: Mapped[uuid.UUID | None] = _user()
    cancel_reason: Mapped[str | None] = mapped_column(Text)


class BillItem(Base):
    __tablename__ = "bill_items"
    __table_args__ = (
        Index("ix_bill_items_bill_id", "bill_id", "position"),
        CheckConstraint("item_status in ('approved', 'pending')", name="item_status"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    bill_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bills.id", ondelete="CASCADE"))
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
    actual_grams: Mapped[int | None] = mapped_column(Integer)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    note: Mapped[str | None] = mapped_column(Text)
    item_status: Mapped[str] = mapped_column(
        Text, default="approved", server_default=text("'approved'")
    )


class BillEvent(Base):
    """Insert-only. `bill_id` has no foreign key, so the record of a discarded draft stays."""

    __tablename__ = "bill_events"
    __table_args__ = (Index("ix_bill_events_bill_id", "bill_id", "created_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    bill_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    actor_id: Mapped[uuid.UUID] = _user(nullable=False)
    type: Mapped[str] = mapped_column(bill_event_type)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
