"""create context_facts table

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-25

The second table in the app (033_Context_Memory) — durable, cross-session
learned facts (user preferences, recurring patterns), distinct from
016_Session_Memory's in-process, per-process session store. Generic
key/value shape, same reasoning as `settings` (0001): a new fact is a new
row, never a schema migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "context_facts",
        sa.Column("key", sa.String(length=128), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("context_facts")
