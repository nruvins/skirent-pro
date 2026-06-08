"""Update inventory prices to current ski-rental market ranges

Revision ID: 20260511_0006
Revises: 20260316_0005
Create Date: 2026-05-11 12:00:00
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20260511_0006"
down_revision: str | None = "20260316_0005"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE equipment_units AS eu
        SET rental_cost = CASE
            WHEN lower(trim(ec.name)) IN ('лижі', 'skis', 'ski') THEN 350
            WHEN lower(trim(ec.name)) IN ('сноуборди', 'snowboards', 'snowboard') THEN 380
            WHEN lower(trim(ec.name)) IN ('шоломи', 'helmets', 'helmet') THEN 100
            WHEN lower(trim(ec.name)) IN ('черевики', 'boots', 'boot') THEN 200
            ELSE eu.rental_cost
        END
        FROM equipment_categories AS ec
        WHERE ec.id = eu.category_id;
        """
    )


def downgrade() -> None:
    # Data migration is intentionally non-reversible.
    pass
