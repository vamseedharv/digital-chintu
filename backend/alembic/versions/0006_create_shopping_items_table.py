"""create shopping_items table

Revision ID: 0006
Revises: 0005
Create Date: 2026-07-26

The sixth table in the app (020_Shopping_List), reusing `reminders`'/
`alarms`'/`todos`' surrogate integer primary key convention. Deliberately
its own table, not a shared "list item" model with `todos` — see
docs/features/020_Shopping_List.md's "Precondition check". No foreign
key to any existing table; no index beyond the primary key, same "small
table" reasoning every other table here already established.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "shopping_items",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("quantity", sa.String(length=50), nullable=True),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("shopping_items")
