"""match: clear original kickoffs no sync could have observed (kickoff-corrections-are-not-postponements D2)

Revision ID: a3c5e7f9b1d2
Revises: f2b4c6d8e0a1
Create Date: 2026-12-29 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'a3c5e7f9b1d2'
down_revision: Union[str, Sequence[str], None] = 'f2b4c6d8e0a1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Before the first sync no move could be watched: these are corrected dates. The next sync
    # records again the postponements the sources list as `[postponed]`.
    op.execute("UPDATE match SET original_kickoff_utc = NULL WHERE original_kickoff_utc < '2026-10-10'")


def downgrade() -> None:
    pass
