"""search_name: an undated season's years from its label

Revision ID: b5d7f9a1c3e4
Revises: a3c5e7f9b1d2
Create Date: 2027-01-01 20:00:00.000000

A season without dates (305 of them, such as the First Division's read from Wikipedia grids) gave no
first or last year, so a competition's last year was its last dated season's. Its label gives both:
`1991-92` starts in 1991 and ends in 1992, `1929` is both.
"""
import importlib.util
from pathlib import Path
from typing import Sequence, Union


# revision identifiers, used by Alembic.
revision: str = 'b5d7f9a1c3e4'
down_revision: Union[str, Sequence[str], None] = 'a3c5e7f9b1d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _previous():  # noqa: ANN202 — a module loaded from a file
    """The view module of f6a8b0c2d4e7, whose view this one changes."""
    path = Path(__file__).with_name("20261224_f6a8b0c2d4e7_goal_scorer_qid.py")
    spec = importlib.util.spec_from_file_location("goal_scorer_qid_f6a8b0c2d4e7", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_DATED = "SELECT id, extract(year FROM starts_on)::int AS first_year, extract(year FROM ends_on)::int AS last_year FROM season"
_LABELLED = r"""SELECT id,
           coalesce(extract(year FROM starts_on)::int, substring(label FROM '^\d{4}')::int) AS first_year,
           coalesce(extract(year FROM ends_on)::int,
                    substring(label FROM '^\d{4}')::int + CASE WHEN label ~ '^\d{4}[-/]\d{2}' THEN 1 ELSE 0 END) AS last_year
    FROM season"""


def upgrade() -> None:
    """Upgrade schema."""
    previous = _previous()
    assert previous.VIEW.count(_DATED) == 1
    previous._view(previous.VIEW.replace(_DATED, _LABELLED))


def downgrade() -> None:
    """Downgrade schema."""
    previous = _previous()
    previous._view(previous.VIEW)
