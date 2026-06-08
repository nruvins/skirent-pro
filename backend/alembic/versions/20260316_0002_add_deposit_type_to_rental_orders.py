"""Add deposit type to rental orders

Revision ID: 20260316_0002
Revises: 20260313_0001
Create Date: 2026-03-16 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20260316_0002"
down_revision: str | None = "20260313_0001"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "rental_orders",
        sa.Column("deposit_type", sa.String(length=30), nullable=False, server_default="cash"),
    )


def downgrade() -> None:
    op.drop_column("rental_orders", "deposit_type")
