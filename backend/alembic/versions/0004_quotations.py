"""customers, quotations, quotation_items, counters (milestone A4)

Revision ID: 0004_quotations
Revises: 0003_catalog
Create Date: 2026-12-10

Forward: enum type quotation_status; tables customers (phone unique), counters (one row per number
series and year), quotations (checks: total = subtotal - discount + round off; approved and billed
rows carry approved_at; edited and edited_at agree) and quotation_items (go with their quotation;
a deleted product or size leaves the line, with the link set to null). quotation_events, made in
0002, gets its foreign key to quotations with ON DELETE CASCADE; rows written before there were
quotations cannot point at one and are removed first.
Rollback: drops that foreign key, empties quotation_events, drops the four tables (children first)
and the enum type. A downgrade deletes every quotation, customer and number counter.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_quotations"
down_revision: str | None = "0003_catalog"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("draft", "confirmed", "approved", "billed", "cancelled")
UNITS = ("pcs", "sheet", "length", "kg", "sqft", "rft", "job")
BASES = ("per_unit", "per_kg")
LENGTHS = ("12ft", "20ft")
EVENT_FK = "fk_quotation_events_quotation_id_quotations"


def _uuid(name: str, nullable: bool = False) -> sa.Column[object]:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def _pk() -> sa.Column[object]:
    return sa.Column(
        "id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False
    )


def _time(name: str, nullable: bool = True) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _stamp(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False)


def _money(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.BigInteger(), nullable=False)


def _fk(table: str, column: str, target: str, ondelete: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def upgrade() -> None:
    status = postgresql.ENUM(*STATUSES, name="quotation_status", create_type=False)
    status.create(op.get_bind(), checkfirst=False)
    unit = postgresql.ENUM(*UNITS, name="selling_unit", create_type=False)
    basis = postgresql.ENUM(*BASES, name="pricing_basis", create_type=False)
    length = postgresql.ENUM(*LENGTHS, name="length_option", create_type=False)

    op.create_table(
        "customers",
        _pk(),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=False),
        sa.Column("town", sa.Text(), nullable=False),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        _stamp("created_at"),
        _stamp("updated_at"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customers")),
        sa.UniqueConstraint("phone", name=op.f("uq_customers_phone")),
    )
    op.create_table(
        "counters",
        sa.Column("series", sa.Text(), nullable=False),
        sa.Column("period", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("next_value", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("series", "period", name=op.f("pk_counters")),
    )
    op.create_table(
        "quotations",
        _pk(),
        sa.Column("number", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        _uuid("customer_id"),
        sa.Column("customer_name", sa.Text(), nullable=False),
        sa.Column("customer_phone", sa.Text(), nullable=False),
        sa.Column("customer_town", sa.Text(), nullable=False),
        sa.Column("customer_address", sa.Text(), nullable=True),
        sa.Column("status", status, nullable=False),
        _uuid("salesperson_id"),
        _money("subtotal_paise"),
        _money("discount_paise"),
        sa.Column("round_off", sa.Boolean(), nullable=False),
        _money("round_off_paise"),
        _money("total_paise"),
        sa.Column("has_estimates", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("internal_notes", sa.Text(), nullable=True),
        _time("quoted_at", nullable=False),
        _time("confirmed_at"),
        _time("approved_at"),
        _uuid("approved_by", nullable=True),
        _time("billed_at"),
        _time("cancelled_at"),
        _time("client_created_at"),
        sa.Column("edited", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        _time("edited_at"),
        _uuid("edited_by", nullable=True),
        _stamp("created_at"),
        _stamp("updated_at"),
        sa.CheckConstraint(
            "total_paise = subtotal_paise - discount_paise + round_off_paise",
            name=op.f("ck_quotations_total_consistent"),
        ),
        sa.CheckConstraint(
            "status not in ('approved', 'billed') or approved_at is not null",
            name=op.f("ck_quotations_approved_has_time"),
        ),
        sa.CheckConstraint(
            "(edited and edited_at is not null) or (not edited and edited_at is null)",
            name=op.f("ck_quotations_edited_consistent"),
        ),
        _fk("quotations", "customer_id", "customers", "RESTRICT"),
        _fk("quotations", "salesperson_id", "users", "RESTRICT"),
        _fk("quotations", "approved_by", "users", "RESTRICT"),
        _fk("quotations", "edited_by", "users", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quotations")),
        sa.UniqueConstraint("number", name=op.f("uq_quotations_number")),
    )
    op.create_index("ix_quotations_quoted_at", "quotations", ["quoted_at"])
    op.create_index("ix_quotations_customer_id", "quotations", ["customer_id"])
    op.create_table(
        "quotation_items",
        _pk(),
        _uuid("quotation_id"),
        sa.Column("position", sa.Integer(), nullable=False),
        _uuid("product_id", nullable=True),
        _uuid("variant_id", nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("size_label", sa.Text(), nullable=True),
        sa.Column("unit", unit, nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("length_option", length, nullable=True),
        sa.Column("sheet_width_mm", sa.Integer(), nullable=True),
        sa.Column("sheet_length_mm", sa.Integer(), nullable=True),
        sa.Column("thickness_mm", sa.Numeric(7, 2), nullable=True),
        sa.Column("pricing_basis", basis, nullable=False),
        _money("rate_paise"),
        sa.Column("estimated_grams", sa.Integer(), nullable=True),
        _money("amount_paise"),
        sa.Column("is_estimate", sa.Boolean(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        _fk("quotation_items", "quotation_id", "quotations", "CASCADE"),
        _fk("quotation_items", "product_id", "products", "SET NULL"),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["product_variants.id"],
            name=op.f("fk_quotation_items_variant_id_product_variants"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quotation_items")),
    )
    op.create_index("ix_quotation_items_quotation_id", "quotation_items", ["quotation_id", "position"])
    op.execute("delete from quotation_events")
    op.create_foreign_key(
        EVENT_FK, "quotation_events", "quotations", ["quotation_id"], ["id"], ondelete="CASCADE"
    )


def downgrade() -> None:
    op.drop_constraint(EVENT_FK, "quotation_events", type_="foreignkey")
    op.execute("delete from quotation_events")
    op.drop_index("ix_quotation_items_quotation_id", table_name="quotation_items")
    op.drop_table("quotation_items")
    op.drop_index("ix_quotations_customer_id", table_name="quotations")
    op.drop_index("ix_quotations_quoted_at", table_name="quotations")
    op.drop_table("quotations")
    op.drop_table("counters")
    op.drop_table("customers")
    op.execute("drop type quotation_status")
