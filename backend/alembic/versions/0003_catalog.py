"""catalog: categories, products, product_variants, product_images (milestone A3)

Revision ID: 0003_catalog
Revises: 0002_users_sessions_events
Create Date: 2026-12-09

Forward: enum types selling_unit, pricing_basis and length_option; tables categories, products,
product_variants and product_images with unique slugs, range checks (rates 0 to 10^12 paise, grams 1
to 10^9) and foreign keys (a category or product cannot be deleted while it still has children or
products: RESTRICT; variants and images go with their product: CASCADE). Millimetre sizes are
numeric(7,2) (decision D55: at most 2 decimals; the API sends them as decimal strings).
Rollback: drops the four tables (children first) and the three enum types. After this revision a
downgrade deletes the whole catalog; the image bytes in S3 are not touched.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_catalog"
down_revision: str | None = "0002_users_sessions_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UNITS = ("pcs", "sheet", "length", "kg", "sqft", "rft", "job")
BASES = ("per_unit", "per_kg")
LENGTHS = ("12ft", "20ft")
MAX_PAISE = 10**12
MAX_GRAMS = 10**9


def _uuid_pk() -> sa.Column[object]:
    return sa.Column(
        "id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False
    )


def _created() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def _updated() -> sa.Column[object]:
    return sa.Column(
        "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def upgrade() -> None:
    bind = op.get_bind()
    unit = postgresql.ENUM(*UNITS, name="selling_unit", create_type=False)
    basis = postgresql.ENUM(*BASES, name="pricing_basis", create_type=False)
    length = postgresql.ENUM(*LENGTHS, name="length_option", create_type=False)
    for e in (unit, basis, length):
        e.create(bind, checkfirst=False)

    op.create_table(
        "categories",
        _uuid_pk(),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("image_path", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        _created(),
        _updated(),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["categories.id"],
            name=op.f("fk_categories_parent_id_categories"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categories")),
        sa.UniqueConstraint("slug", name=op.f("uq_categories_slug")),
    )
    op.create_table(
        "products",
        _uuid_pk(),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("grade", sa.Text(), nullable=True),
        sa.Column("finish", sa.Text(), nullable=True),
        sa.Column("selling_unit", unit, nullable=False),
        sa.Column("pricing_basis", basis, nullable=False),
        sa.Column("default_rate_paise", sa.BigInteger(), nullable=True),
        sa.Column("specs", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        _created(),
        _updated(),
        sa.CheckConstraint(
            f"default_rate_paise is null or (default_rate_paise >= 0 and default_rate_paise <= {MAX_PAISE})",
            name=op.f("ck_products_rate_range"),
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_products_category_id_categories"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_products")),
        sa.UniqueConstraint("slug", name=op.f("uq_products_slug")),
    )
    op.create_index("ix_products_category_id", "products", ["category_id"])
    op.create_table(
        "product_variants",
        _uuid_pk(),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("size_mm", sa.Numeric(7, 2), nullable=True),
        sa.Column("thickness_mm", sa.Numeric(7, 2), nullable=True),
        sa.Column("length_option", length, nullable=True),
        sa.Column("sheet_width_mm", sa.Integer(), nullable=True),
        sa.Column("sheet_length_mm", sa.Integer(), nullable=True),
        sa.Column("default_rate_paise", sa.BigInteger(), nullable=True),
        sa.Column("approx_grams_per_unit", sa.Integer(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        _created(),
        _updated(),
        sa.CheckConstraint(
            f"default_rate_paise is null or (default_rate_paise >= 0 and default_rate_paise <= {MAX_PAISE})",
            name=op.f("ck_product_variants_rate_range"),
        ),
        sa.CheckConstraint(
            f"approx_grams_per_unit is null or (approx_grams_per_unit > 0 and approx_grams_per_unit <= {MAX_GRAMS})",
            name=op.f("ck_product_variants_grams_range"),
        ),
        sa.CheckConstraint(
            "size_mm is null or size_mm > 0", name=op.f("ck_product_variants_size_positive")
        ),
        sa.CheckConstraint(
            "thickness_mm is null or thickness_mm > 0",
            name=op.f("ck_product_variants_thickness_positive"),
        ),
        sa.CheckConstraint(
            "(sheet_width_mm is null or sheet_width_mm > 0) and (sheet_length_mm is null or sheet_length_mm > 0)",
            name=op.f("ck_product_variants_sheet_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_product_variants_product_id_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_variants")),
    )
    op.create_index(
        "ix_product_variants_product_id", "product_variants", ["product_id", "sort_order"]
    )
    op.create_table(
        "product_images",
        _uuid_pk(),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("alt_text", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        _created(),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f("fk_product_images_product_id_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_images")),
    )
    op.create_index("ix_product_images_product_id", "product_images", ["product_id", "sort_order"])


def downgrade() -> None:
    op.drop_index("ix_product_images_product_id", table_name="product_images")
    op.drop_table("product_images")
    op.drop_index("ix_product_variants_product_id", table_name="product_variants")
    op.drop_table("product_variants")
    op.drop_index("ix_products_category_id", table_name="products")
    op.drop_table("products")
    op.drop_table("categories")
    op.execute("drop type length_option")
    op.execute("drop type pricing_basis")
    op.execute("drop type selling_unit")
