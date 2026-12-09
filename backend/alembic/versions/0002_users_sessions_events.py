"""users, sessions and quotation_events (milestone A2)

Revision ID: 0002_users_sessions_events
Revises: 0001_baseline
Create Date: 2026-12-09

Forward: enum types user_role and quotation_event_type; tables users, sessions, quotation_events;
the function quotation_events_refuse_update() and the trigger that makes quotation_events insert-only
(UPDATE is refused; the quotation foreign key and the cascade delete with the quotation arrive in A4).
Rollback: drops the trigger, the function, the three tables (children first) and both enum types.
No data exists before this revision, so nothing is lost; after it a downgrade deletes all users.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_users_sessions_events"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLES = ("owner", "office", "sales", "accountant")
EVENT_TYPES = (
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
    bind = op.get_bind()
    role = postgresql.ENUM(*ROLES, name="user_role", create_type=False)
    event_type = postgresql.ENUM(*EVENT_TYPES, name="quotation_event_type", create_type=False)
    role.create(bind, checkfirst=False)
    event_type.create(bind, checkfirst=False)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("full_name", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("role", role, nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("must_change_password", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("failed_login_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("email = lower(email)", name=op.f("ck_users_email_lower")),
        sa.CheckConstraint("failed_login_count >= 0", name=op.f("ck_users_failed_login_count_not_negative")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("csrf_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_sessions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sessions_token_hash")),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_table(
        "quotation_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("quotation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("type", event_type, nullable=False),
        sa.Column("payload", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_quotation_events_actor_id_users"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quotation_events")),
    )
    op.create_index("ix_quotation_events_quotation_id", "quotation_events", ["quotation_id", "created_at"])
    op.execute(
        """
        create function quotation_events_refuse_update() returns trigger language plpgsql as $$
        begin
            raise exception 'quotation_events is insert-only';
        end;
        $$
        """
    )
    op.execute(
        "create trigger quotation_events_insert_only before update on quotation_events "
        "for each row execute function quotation_events_refuse_update()"
    )


def downgrade() -> None:
    op.execute("drop trigger quotation_events_insert_only on quotation_events")
    op.execute("drop function quotation_events_refuse_update()")
    op.drop_index("ix_quotation_events_quotation_id", table_name="quotation_events")
    op.drop_table("quotation_events")
    op.drop_index("ix_sessions_user_id", table_name="sessions")
    op.drop_table("sessions")
    op.drop_table("users")
    op.execute("drop type quotation_event_type")
    op.execute("drop type user_role")
