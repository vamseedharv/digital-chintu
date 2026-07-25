"""create alarms table

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-25

The fourth table in the app (018_Alarms). Reuses `reminders`' surrogate
integer primary key convention (no natural unique key for an alarm
either). `time_of_day` is a bare SQL TIME (no timezone) and `days_of_week`
a comma-separated string — see app/db/models.py's AlarmModel docstring
and app/domain/alarms.py's module docstring for why alarms are
deliberately server/device local wall-clock time, unlike reminders' UTC
`remind_at`. No index beyond the primary key, same "small table" reasoning
every prior migration here has used.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "alarms",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("time_of_day", sa.Time(), nullable=False),
        sa.Column("days_of_week", sa.String(length=64), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("last_fired_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("alarms")
