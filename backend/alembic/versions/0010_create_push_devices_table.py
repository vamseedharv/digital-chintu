"""create push_devices table

Revision ID: 0010
Revises: 0009
Create Date: 2026-07-29

The tenth table in the app — a mobile push-notification device
registry (038_Mobile_API). `push_token` is a natural, caller-chosen
primary key (same shape `settings`/`context_facts` already use for
their own key/value tables) rather than a surrogate integer id —
re-registering the same token is an upsert, never a new row. Registry
only: no code anywhere in this app reads this table to actually send a
push yet (see app/domain/push_devices.py's own docstring for the
`NotificationSink` extension point a future push-delivery feature
would implement, querying this table for who to notify).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "push_devices",
        sa.Column("push_token", sa.String(length=500), primary_key=True),
        sa.Column("platform", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("push_devices")
