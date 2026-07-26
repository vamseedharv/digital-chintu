"""create secrets table

Revision ID: 0008
Revises: 0007
Create Date: 2026-07-26

The eighth table in the app — groundwork for Phase 5 (Media & Info)
integrations needing API keys/OAuth tokens (023_Weather is the first
consumer), resolving BACKLOG.md's "Decide a secrets-management story
before Phase 5" item. Generic key/value shape, same reasoning as
`settings`/`context_facts`: a new secret is a new row, never a schema
migration — but unlike those two tables, `ciphertext` is never plaintext
(see docs/architecture/06_SECURITY.md's "Secrets management" section).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "secrets",
        sa.Column("name", sa.String(length=128), primary_key=True),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("secrets")
