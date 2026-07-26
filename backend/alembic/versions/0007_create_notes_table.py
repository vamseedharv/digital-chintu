"""create notes table

Revision ID: 0007
Revises: 0006
Create Date: 2026-07-26

The seventh table in the app (021_Notes), reusing `reminders`'/
`alarms`'/`todos`'/`shopping_items`' surrogate integer primary key
convention. No foreign key to any existing table; no index beyond the
primary key, same "small table" reasoning every other table here already
established. No dedicated search-index column — in-app search (see
docs/features/021_Notes.md) filters directly against `title`/`body`, so
no schema change was needed to support it.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notes",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(length=200), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("notes")
