"""create reminders table

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-25

The third table in the app (017_Reminders) — and the first with a
surrogate integer primary key rather than a natural string one (a
reminder has no natural unique key the way a settings/context-fact key
does). No foreign key to either existing table; no index beyond the
primary key, same "small table" reasoning `settings`/`context_facts`
already established.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "reminders",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("remind_at", sa.DateTime(), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("fired_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("reminders")
