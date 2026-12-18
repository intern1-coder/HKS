"""settings: which company details the PDFs print (milestone A6, decision D60)

Revision ID: 0008_settings_display
Revises: 0007_settings_jobs
Create Date: 2026-12-18

Forward: four true/false columns on `settings` (show_company_name, show_address, show_phone,
show_email), all true so every PDF looks as before until the owner turns one off; and a check
that `auto_delete_days` is 1 to 365 (existing rows hold 15).
Rollback: drops the check and the four columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_settings_display"
down_revision: str | None = "0007_settings_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("show_company_name", "show_address", "show_phone", "show_email")


def upgrade() -> None:
    for name in COLUMNS:
        op.add_column(
            "settings",
            sa.Column(name, sa.Boolean(), server_default=sa.text("true"), nullable=False),
        )
    op.create_check_constraint(
        "auto_delete_days_range", "settings", "auto_delete_days between 1 and 365"
    )


def downgrade() -> None:
    op.drop_constraint("auto_delete_days_range", "settings", type_="check")
    for name in reversed(COLUMNS):
        op.drop_column("settings", name)
