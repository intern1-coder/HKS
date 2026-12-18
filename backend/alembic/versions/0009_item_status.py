"""quotation_items.item_status and bill_items.item_status (decision D62)

Revision ID: 0009_item_status
Revises: 0008_settings_display
Create Date: 2026-12-19

Forward: a text column `item_status` ('approved' or 'pending') on quotation_items and bill_items,
default 'approved' so every stored line stays as it was; a check that only those two values are
used. A pending line is an item added by sales or office that the owner has not approved.
Rollback: drops the check and the column; the statuses are lost (every line reads as approved).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_item_status"
down_revision: str | None = "0008_settings_display"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("quotation_items", "bill_items")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(
            table,
            sa.Column("item_status", sa.Text(), server_default=sa.text("'approved'"), nullable=False),
        )
        op.create_check_constraint("item_status", table, "item_status in ('approved', 'pending')")


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_constraint("item_status", table, type_="check")
        op.drop_column(table, "item_status")
