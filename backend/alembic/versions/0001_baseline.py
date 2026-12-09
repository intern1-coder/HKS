"""baseline: the empty starting point of the schema history

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-09

Forward: nothing to create. The tables arrive with the milestone that needs them (users and
sessions in A2, catalog in A3, and so on); this revision only gives Alembic a first step so
`upgrade head`, `downgrade base` and `upgrade head` can be proved from the start (case A1-02).
Rollback: nothing to undo.
"""

from collections.abc import Sequence

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
