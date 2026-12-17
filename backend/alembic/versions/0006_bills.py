"""bills, bill_items, bill_events (milestone A5)

Revision ID: 0006_bills
Revises: 0005_quotation_lock
Create Date: 2026-12-11

Forward: enum types bill_status and bill_event_type; tables bills (number unique; one draft or
issued bill per quotation; an issued or cancelled bill carries its number, snapshot and PDF key),
bill_items (go with their bill; a deleted product or size leaves the line) and bill_events
(insert-only, kept when a draft is discarded).
Rollback: drops the three tables and their types, removes the bill number counter and puts billed
quotations back to approved. A downgrade deletes every bill; stored PDFs stay in the bucket, and
numbers would start again at 0001, so never downgrade a database with real bills.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_bills"
down_revision: str | None = "0005_quotation_lock"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("draft", "issued", "cancelled")
EVENT_TYPES = ("created", "edited", "weights_entered", "issued", "cancelled", "discarded")
UNITS = ("pcs", "sheet", "length", "kg", "sqft", "rft", "job")
BASES = ("per_unit", "per_kg")
LENGTHS = ("12ft", "20ft")


def _uuid(name: str, nullable: bool = False) -> sa.Column[object]:
    return sa.Column(name, postgresql.UUID(as_uuid=True), nullable=nullable)


def _pk() -> sa.Column[object]:
    return sa.Column(
        "id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False
    )


def _time(name: str, nullable: bool = True) -> sa.Column[object]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _money(name: str) -> sa.Column[object]:
    return sa.Column(name, sa.BigInteger(), nullable=False)


def _fk(table: str, column: str, target: str, ondelete: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def upgrade() -> None:
    bind = op.get_bind()
    status = postgresql.ENUM(*STATUSES, name="bill_status", create_type=False)
    event_type = postgresql.ENUM(*EVENT_TYPES, name="bill_event_type", create_type=False)
    status.create(bind, checkfirst=False)
    event_type.create(bind, checkfirst=False)
    unit = postgresql.ENUM(*UNITS, name="selling_unit", create_type=False)
    basis = postgresql.ENUM(*BASES, name="pricing_basis", create_type=False)
    length = postgresql.ENUM(*LENGTHS, name="length_option", create_type=False)

    op.create_table(
        "bills",
        _pk(),
        _uuid("quotation_id", nullable=True),
        sa.Column("number", sa.Text(), nullable=True),
        sa.Column("status", status, nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        _uuid("customer_id"),
        sa.Column("customer_name", sa.Text(), nullable=False),
        sa.Column("customer_phone", sa.Text(), nullable=False),
        sa.Column("customer_town", sa.Text(), nullable=False),
        sa.Column("customer_address", sa.Text(), nullable=True),
        _money("subtotal_paise"),
        _money("discount_paise"),
        sa.Column("round_off", sa.Boolean(), nullable=False),
        _money("round_off_paise"),
        _money("total_paise"),
        _uuid("created_by"),
        _time("created_at", nullable=False),
        sa.Column("checked_confirmed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        _time("issued_at"),
        _uuid("issued_by", nullable=True),
        sa.Column("snapshot", postgresql.JSONB(), nullable=True),
        sa.Column("pdf_key", sa.Text(), nullable=True),
        _time("cancelled_at"),
        _uuid("cancelled_by", nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "total_paise = greatest(subtotal_paise - discount_paise, 0) + round_off_paise",
            name=op.f("ck_bills_total_consistent"),
        ),
        sa.CheckConstraint(
            "status = 'draft' or (number is not null and snapshot is not null "
            "and pdf_key is not null and issued_at is not null)",
            name=op.f("ck_bills_issued_is_frozen"),
        ),
        _fk("bills", "quotation_id", "quotations", "RESTRICT"),
        _fk("bills", "customer_id", "customers", "RESTRICT"),
        _fk("bills", "created_by", "users", "RESTRICT"),
        _fk("bills", "issued_by", "users", "RESTRICT"),
        _fk("bills", "cancelled_by", "users", "RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bills")),
        sa.UniqueConstraint("number", name=op.f("uq_bills_number")),
    )
    op.create_index(
        "uq_bills_live_quotation",
        "bills",
        ["quotation_id"],
        unique=True,
        postgresql_where=sa.text("status in ('draft', 'issued')"),
    )
    op.create_index("ix_bills_created_at", "bills", ["created_at"])
    op.create_index("ix_bills_customer_id", "bills", ["customer_id"])
    op.create_table(
        "bill_items",
        _pk(),
        _uuid("bill_id"),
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
        sa.Column("actual_grams", sa.Integer(), nullable=True),
        _money("amount_paise"),
        sa.Column("note", sa.Text(), nullable=True),
        _fk("bill_items", "bill_id", "bills", "CASCADE"),
        _fk("bill_items", "product_id", "products", "SET NULL"),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["product_variants.id"],
            name=op.f("fk_bill_items_variant_id_product_variants"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_items")),
    )
    op.create_index("ix_bill_items_bill_id", "bill_items", ["bill_id", "position"])
    op.create_table(
        "bill_events",
        _pk(),
        _uuid("bill_id"),
        _uuid("actor_id"),
        sa.Column("type", event_type, nullable=False),
        sa.Column("payload", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        _fk("bill_events", "actor_id", "users", "RESTRICT"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bill_events")),
    )
    op.create_index("ix_bill_events_bill_id", "bill_events", ["bill_id", "created_at"])
    op.execute(
        """
        create function bill_events_refuse_update() returns trigger language plpgsql as $$
        begin
            raise exception 'bill_events is insert-only';
        end;
        $$
        """
    )
    op.execute(
        "create trigger bill_events_insert_only before update on bill_events "
        "for each row execute function bill_events_refuse_update()"
    )


def downgrade() -> None:
    op.execute("drop trigger bill_events_insert_only on bill_events")
    op.execute("drop function bill_events_refuse_update()")
    op.drop_table("bill_events")
    op.drop_table("bill_items")
    op.drop_table("bills")
    op.execute("drop type bill_event_type")
    op.execute("drop type bill_status")
    op.execute("delete from counters where series = 'bill'")
    op.execute("update quotations set status = 'approved', billed_at = null where status = 'billed'")
