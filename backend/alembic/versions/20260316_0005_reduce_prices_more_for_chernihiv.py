"""Reduce equipment prices for local market

Revision ID: 20260316_0005
Revises: 20260316_0004
Create Date: 2026-03-16 14:40:00
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20260316_0005"
down_revision: str | None = "20260316_0004"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE equipment_units AS eu
        SET rental_cost = CASE
            WHEN lower(trim(ec.name)) IN ('лижі', 'skis', 'ski') THEN 1500
            WHEN lower(trim(ec.name)) IN ('сноуборди', 'snowboards', 'snowboard') THEN 1900
            WHEN lower(trim(ec.name)) IN ('шоломи', 'helmets', 'helmet') THEN 450
            WHEN lower(trim(ec.name)) IN ('черевики', 'boots', 'boot') THEN 850
            ELSE eu.rental_cost
        END
        FROM equipment_categories AS ec
        WHERE ec.id = eu.category_id
          AND eu.rental_cost > CASE
              WHEN lower(trim(ec.name)) IN ('лижі', 'skis', 'ski') THEN 1500
              WHEN lower(trim(ec.name)) IN ('сноуборди', 'snowboards', 'snowboard') THEN 1900
              WHEN lower(trim(ec.name)) IN ('шоломи', 'helmets', 'helmet') THEN 450
              WHEN lower(trim(ec.name)) IN ('черевики', 'boots', 'boot') THEN 850
              ELSE eu.rental_cost
          END;
        """
    )


def downgrade() -> None:
    # Data migration is intentionally non-reversible.
    pass
