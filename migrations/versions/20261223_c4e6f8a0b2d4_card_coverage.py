"""card coverage: `cards` gets its own enum, with `dismissals` for seasons listing only sendings-off

Revision ID: c4e6f8a0b2d4
Revises: a1b3c5d7e9f2
Create Date: 2026-12-23 12:00:00.000000

(eredivisie-venues-and-red-cards, design D5)
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c4e6f8a0b2d4'
down_revision: Union[str, Sequence[str], None] = 'a1b3c5d7e9f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE TYPE card_coverage AS ENUM ('full', 'dismissals', 'none')")
    op.execute("ALTER TABLE season ALTER COLUMN cards_coverage DROP DEFAULT")
    op.execute("ALTER TABLE season ALTER COLUMN cards_coverage TYPE card_coverage USING cards_coverage::text::card_coverage")
    op.execute("ALTER TABLE season ALTER COLUMN cards_coverage SET DEFAULT 'none'")


def downgrade() -> None:
    """Downgrade schema: a season with `dismissals` goes back to `none`."""
    op.execute("ALTER TABLE season ALTER COLUMN cards_coverage DROP DEFAULT")
    op.execute(
        "ALTER TABLE season ALTER COLUMN cards_coverage TYPE coverage "
        "USING (CASE cards_coverage WHEN 'dismissals' THEN 'none' ELSE cards_coverage::text END)::coverage"
    )
    op.execute("ALTER TABLE season ALTER COLUMN cards_coverage SET DEFAULT 'none'")
    op.execute("DROP TYPE card_coverage")
