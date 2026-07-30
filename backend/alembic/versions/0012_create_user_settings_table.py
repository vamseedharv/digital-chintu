"""create user_settings table

Revision ID: 0012
Revises: 0011
Create Date: 2026-07-30

The twelfth table in the app — per-profile settings overrides
(037_User_Profiles), scoped by `user_id` (no foreign key to `users.id`
— same "no foreign keys yet" convention every other table in this app
already accepts; see docs/architecture/03_DATABASE_DESIGN.md). Mirrors
`settings`' own generic key/value shape, composite-keyed by
`(user_id, key)` instead of `key` alone.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_settings",
        sa.Column("user_id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_settings")
