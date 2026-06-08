"""Initial schema

Revision ID: 20260313_0001
Revises:
Create Date: 2026-03-13 19:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20260313_0001"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("role_name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_roles_role_name", "roles", ["role_name"], unique=True)

    op.create_table(
        "order_statuses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("status_name", sa.String(length=50), nullable=False),
    )
    op.create_index("ix_order_statuses_status_name", "order_statuses", ["status_name"], unique=True)

    op.create_table(
        "equipment_categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("equipment_categories.id"), nullable=True),
    )
    op.create_index("ix_equipment_categories_name", "equipment_categories", ["name"], unique=True)
    op.create_index(
        "ix_equipment_categories_parent_id",
        "equipment_categories",
        ["parent_id"],
        unique=False,
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=80), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role_id", sa.Integer(), sa.ForeignKey("roles.id"), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_role_id", "users", ["role_id"], unique=False)

    op.create_table(
        "clients",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("phone_number", sa.String(length=30), nullable=False),
        sa.Column("document_number", sa.String(length=50), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_clients_phone_number", "clients", ["phone_number"], unique=False)
    op.create_index("ix_clients_document_number", "clients", ["document_number"], unique=True)

    op.create_table(
        "equipment_units",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("equipment_categories.id"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("brand_model", sa.String(length=120), nullable=False),
        sa.Column("size", sa.String(length=40), nullable=True),
        sa.Column("rental_cost", sa.Numeric(10, 2), nullable=False),
        sa.Column(
            "current_status",
            sa.Enum(
                "available",
                "reserved",
                "issued",
                "maintenance",
                name="equipment_status",
            ),
            nullable=False,
            server_default="available",
        ),
        sa.Column("technical_condition", sa.String(length=120), nullable=False, server_default="good"),
        sa.Column("is_package", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_equipment_units_category_id", "equipment_units", ["category_id"], unique=False)
    op.create_index("ix_equipment_units_name", "equipment_units", ["name"], unique=False)
    op.create_index("ix_equipment_units_brand_model", "equipment_units", ["brand_model"], unique=False)
    op.create_index("ix_equipment_units_size", "equipment_units", ["size"], unique=False)
    op.create_index("ix_equipment_units_current_status", "equipment_units", ["current_status"], unique=False)

    op.create_table(
        "package_details",
        sa.Column("package_id", sa.Integer(), sa.ForeignKey("equipment_units.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("equipment_units.id", ondelete="CASCADE"), nullable=False),
        sa.Column("is_optional", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.PrimaryKeyConstraint("package_id", "item_id"),
    )

    op.create_table(
        "rental_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id"), nullable=False),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status_id", sa.Integer(), sa.ForeignKey("order_statuses.id"), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expected_return_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_return_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_amount", sa.Numeric(10, 2), nullable=False, server_default="0"),
    )
    op.create_index("ix_rental_orders_client_id", "rental_orders", ["client_id"], unique=False)
    op.create_index("ix_rental_orders_employee_id", "rental_orders", ["employee_id"], unique=False)
    op.create_index("ix_rental_orders_status_id", "rental_orders", ["status_id"], unique=False)
    op.create_index(
        "ix_rental_orders_client_start_time",
        "rental_orders",
        ["client_id", "start_time"],
        unique=False,
    )

    op.create_table(
        "order_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("rental_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment_units.id"), nullable=False),
        sa.Column("locked_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("discount_applied", sa.Numeric(10, 2), nullable=False, server_default="0"),
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"], unique=False)
    op.create_index("ix_order_items_equipment_id", "order_items", ["equipment_id"], unique=False)

    op.create_table(
        "maintenance_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment_units.id"), nullable=False),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("service_date", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("maintenance_type", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("cost", sa.Numeric(10, 2), nullable=False, server_default="0"),
    )
    op.create_index("ix_maintenance_history_equipment_id", "maintenance_history", ["equipment_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_maintenance_history_equipment_id", table_name="maintenance_history")
    op.drop_table("maintenance_history")

    op.drop_index("ix_order_items_equipment_id", table_name="order_items")
    op.drop_index("ix_order_items_order_id", table_name="order_items")
    op.drop_table("order_items")

    op.drop_index("ix_rental_orders_client_start_time", table_name="rental_orders")
    op.drop_index("ix_rental_orders_status_id", table_name="rental_orders")
    op.drop_index("ix_rental_orders_employee_id", table_name="rental_orders")
    op.drop_index("ix_rental_orders_client_id", table_name="rental_orders")
    op.drop_table("rental_orders")

    op.drop_table("package_details")

    op.drop_index("ix_equipment_units_current_status", table_name="equipment_units")
    op.drop_index("ix_equipment_units_size", table_name="equipment_units")
    op.drop_index("ix_equipment_units_brand_model", table_name="equipment_units")
    op.drop_index("ix_equipment_units_name", table_name="equipment_units")
    op.drop_index("ix_equipment_units_category_id", table_name="equipment_units")
    op.drop_table("equipment_units")

    op.drop_index("ix_clients_document_number", table_name="clients")
    op.drop_index("ix_clients_phone_number", table_name="clients")
    op.drop_table("clients")

    op.drop_index("ix_users_role_id", table_name="users")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    op.drop_index("ix_equipment_categories_parent_id", table_name="equipment_categories")
    op.drop_index("ix_equipment_categories_name", table_name="equipment_categories")
    op.drop_table("equipment_categories")

    op.drop_index("ix_order_statuses_status_name", table_name="order_statuses")
    op.drop_table("order_statuses")

    op.drop_index("ix_roles_role_name", table_name="roles")
    op.drop_table("roles")

    op.execute("DROP TYPE IF EXISTS equipment_status")
