"""Reprice existing inventory and recalculate order totals

Revision ID: 20260316_0003
Revises: 20260316_0002
Create Date: 2026-03-16 13:10:00
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20260316_0003"
down_revision: str | None = "20260316_0002"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE equipment_units AS eu
        SET rental_cost = GREATEST(
            eu.rental_cost,
            CASE
                WHEN lower(trim(ec.name)) IN ('лижі', 'skis', 'ski') THEN 2500
                WHEN lower(trim(ec.name)) IN ('сноуборди', 'snowboards', 'snowboard') THEN 3200
                WHEN lower(trim(ec.name)) IN ('шоломи', 'helmets', 'helmet') THEN 900
                WHEN lower(trim(ec.name)) IN ('черевики', 'boots', 'boot') THEN 1700
                ELSE eu.rental_cost
            END
        )
        FROM equipment_categories AS ec
        WHERE ec.id = eu.category_id;
        """
    )

    op.execute(
        """
        UPDATE order_items AS oi
        SET locked_price = eu.rental_cost
        FROM equipment_units AS eu
        WHERE eu.id = oi.equipment_id;
        """
    )

    op.execute(
        """
        WITH order_days AS (
            SELECT
                ro.id,
                GREATEST(
                    1,
                    CEIL(EXTRACT(EPOCH FROM (ro.expected_return_time - ro.start_time)) / 86400.0)
                )::numeric AS days
            FROM rental_orders AS ro
        ),
        order_totals AS (
            SELECT
                oi.order_id,
                SUM((oi.locked_price - oi.discount_applied) * od.days) AS new_total
            FROM order_items AS oi
            JOIN order_days AS od ON od.id = oi.order_id
            GROUP BY oi.order_id
        )
        UPDATE rental_orders AS ro
        SET total_amount = COALESCE(ot.new_total, 0)
        FROM order_totals AS ot
        WHERE ot.order_id = ro.id;
        """
    )


def downgrade() -> None:
    # Data migration is intentionally non-reversible.
    pass
