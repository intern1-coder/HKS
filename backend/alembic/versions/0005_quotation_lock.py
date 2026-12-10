"""a lock on each quotation (milestone A4)

Revision ID: 0005_quotation_lock
Revises: 0004_quotations
Create Date: 2026-12-10

Forward: quotations gets `locked` and `locks_by_default` (both true for existing rows), and the event
types `locked` and `unlocked`.
Rollback: deletes the `locked` and `unlocked` events (PostgreSQL cannot drop a value from an enum, so
the type is made again without them) and drops the two columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_quotation_lock"
down_revision: str | None = "0004_quotations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_TYPES = (
    "created",
    "edited",
    "confirmed",
    "approved",
    "revised",
    "billed",
    "bill_cancelled",
    "cancelled",
    "pdf_generated",
)


def upgrade() -> None:
    for name in ("locked", "locks_by_default"):
        op.add_column(
            "quotations",
            sa.Column(name, sa.Boolean(), server_default=sa.text("true"), nullable=False),
        )
    for value in ("locked", "unlocked"):
        op.execute(f"alter type quotation_event_type add value '{value}'")


def downgrade() -> None:
    op.execute("delete from quotation_events where type::text in ('locked', 'unlocked')")
    op.execute("alter type quotation_event_type rename to quotation_event_type_old")
    old = postgresql.ENUM(*OLD_TYPES, name="quotation_event_type", create_type=False)
    old.create(op.get_bind(), checkfirst=False)
    op.execute(
        "alter table quotation_events alter column type type quotation_event_type "
        "using type::text::quotation_event_type"
    )
    op.execute("drop type quotation_event_type_old")
    op.drop_column("quotations", "locks_by_default")
    op.drop_column("quotations", "locked")
