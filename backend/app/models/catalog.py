"""categories, products, product_variants and product_images (docs/DATABASE.md)."""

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

SELLING_UNITS = ("pcs", "sheet", "length", "kg", "sqft", "rft", "job")
PRICING_BASES = ("per_unit", "per_kg")
LENGTH_OPTIONS = ("12ft", "20ft")
MAX_PAISE = 10**12
MAX_GRAMS = 10**9
RATE_CHECK = (
    f"default_rate_paise is null or (default_rate_paise >= 0 and default_rate_paise <= {MAX_PAISE})"
)
GRAMS_CHECK = (
    "approx_grams_per_unit is null or "
    f"(approx_grams_per_unit > 0 and approx_grams_per_unit <= {MAX_GRAMS})"
)
SHEET_CHECK = (
    "(sheet_width_mm is null or sheet_width_mm > 0) and "
    "(sheet_length_mm is null or sheet_length_mm > 0)"
)

selling_unit = ENUM(*SELLING_UNITS, name="selling_unit", create_type=False)
pricing_basis = ENUM(*PRICING_BASES, name="pricing_basis", create_type=False)
length_option = ENUM(*LENGTH_OPTIONS, name="length_option", create_type=False)


EDITED_CHECK = "(edited and edited_at is not null) or (not edited and edited_at is null)"


def _edited() -> Mapped[bool]:
    return mapped_column(Boolean, server_default=text("false"), default=False)


def _edited_at() -> Mapped[datetime | None]:
    return mapped_column(DateTime(timezone=True))


def _edited_by() -> Mapped[uuid.UUID | None]:
    return mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (CheckConstraint(EDITED_CHECK, name="edited_consistent"),)

    id: Mapped[uuid.UUID] = _id()
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str] = mapped_column(Text, server_default=text("''"), default="")
    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"), default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False)
    edited: Mapped[bool] = _edited()
    edited_at: Mapped[datetime | None] = _edited_at()
    edited_by: Mapped[uuid.UUID | None] = _edited_by()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint(RATE_CHECK, name="rate_range"),
        CheckConstraint(EDITED_CHECK, name="edited_consistent"),
        Index("ix_products_category_id", "category_id"),
    )

    id: Mapped[uuid.UUID] = _id()
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str] = mapped_column(Text, server_default=text("''"), default="")
    grade: Mapped[str | None] = mapped_column(Text)
    finish: Mapped[str | None] = mapped_column(Text)
    selling_unit: Mapped[str] = mapped_column(selling_unit)
    pricing_basis: Mapped[str] = mapped_column(pricing_basis)
    default_rate_paise: Mapped[int | None] = mapped_column(BigInteger)
    specs: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb"), default=dict
    )
    is_published: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), default=True)
    edited: Mapped[bool] = _edited()
    edited_at: Mapped[datetime | None] = _edited_at()
    edited_by: Mapped[uuid.UUID | None] = _edited_by()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ProductVariant(Base):
    __tablename__ = "product_variants"
    __table_args__ = (
        CheckConstraint(RATE_CHECK, name="rate_range"),
        CheckConstraint(GRAMS_CHECK, name="grams_range"),
        CheckConstraint("size_mm is null or size_mm > 0", name="size_positive"),
        CheckConstraint("thickness_mm is null or thickness_mm > 0", name="thickness_positive"),
        CheckConstraint(SHEET_CHECK, name="sheet_positive"),
        CheckConstraint(EDITED_CHECK, name="edited_consistent"),
        Index("ix_product_variants_product_id", "product_id", "sort_order"),
    )

    id: Mapped[uuid.UUID] = _id()
    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    label: Mapped[str] = mapped_column(Text)
    # D55: millimetres with at most 2 decimals, sent to the API as decimal strings.
    size_mm: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    thickness_mm: Mapped[Decimal | None] = mapped_column(Numeric(7, 2))
    length_option: Mapped[str | None] = mapped_column(length_option)
    sheet_width_mm: Mapped[int | None] = mapped_column(Integer)
    sheet_length_mm: Mapped[int | None] = mapped_column(Integer)
    default_rate_paise: Mapped[int | None] = mapped_column(BigInteger)
    approx_grams_per_unit: Mapped[int | None] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer, server_default=text("0"), default=0)
    edited: Mapped[bool] = _edited()
    edited_at: Mapped[datetime | None] = _edited_at()
    edited_by: Mapped[uuid.UUID | None] = _edited_by()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
