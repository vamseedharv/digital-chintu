"""create users table

Revision ID: 0011
Revises: 0010
Create Date: 2026-07-30

The eleventh table in the app — household user profiles
(037_User_Profiles), the first real multi-user account model. `username`
is a natural, caller-chosen unique key (case-sensitive), but the primary
key is a surrogate integer `id` (like `reminders`/`alarms`/`todos`
onward) rather than `username` itself, so a future rename doesn't
require changing every referencing row. `password_hash` is never
plaintext — see app/core/security/password_hashing.py.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(length=64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("avatar_color", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("users")
