"""match verification: GOALS aspect

Revision ID: d0f2a4b6c8e1
Revises: c9e1f3a5b7d0
Create Date: 2026-12-26 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'd0f2a4b6c8e1'
down_revision: Union[str, Sequence[str], None] = 'c9e1f3a5b7d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE verification_aspect ADD VALUE IF NOT EXISTS 'GOALS'")


def downgrade() -> None:
    # Postgres can't drop an enum value: drop the GOALS rows and rebuild the type without it.
    op.execute("DELETE FROM match_verification WHERE aspect = 'GOALS'")
    op.execute("ALTER TYPE verification_aspect RENAME TO verification_aspect_old")
    op.execute("CREATE TYPE verification_aspect AS ENUM ('RESULT', 'EVENTS')")
    op.execute(
        "ALTER TABLE match_verification ALTER COLUMN aspect TYPE verification_aspect "
        "USING aspect::text::verification_aspect"
    )
    op.execute("DROP TYPE verification_aspect_old")
