"""scorer coverage: `scorers` gets its own enum, with `partial` for seasons listing some matches' scorers

Revision ID: a7b9c1d3e5f8
Revises: f6a8b0c2d4e7
Create Date: 2026-12-24 12:00:00.000000

(league-goals-from-openliga, design D3)
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a7b9c1d3e5f8'
down_revision: Union[str, Sequence[str], None] = 'f6a8b0c2d4e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE TYPE scorer_coverage AS ENUM ('full', 'partial', 'none')")
    op.execute(
        "ALTER TABLE season ALTER COLUMN scorers_coverage TYPE scorer_coverage "
        "USING scorers_coverage::text::scorer_coverage"
    )


def downgrade() -> None:
    """Downgrade schema: a season with `partial` goes back to `full`, the old "lists scorers"."""
    op.execute(
        "ALTER TABLE season ALTER COLUMN scorers_coverage TYPE coverage "
        "USING (CASE scorers_coverage WHEN 'partial' THEN 'full' ELSE scorers_coverage::text END)::coverage"
    )
    op.execute("DROP TYPE scorer_coverage")
