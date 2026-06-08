from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.client import Client
    from app.db.models.order_item import OrderItem
    from app.db.models.order_status import OrderStatus
    from app.db.models.user import User


class RentalOrder(Base):
    __tablename__ = "rental_orders"
    __table_args__ = (
        Index("ix_rental_orders_client_start_time", "client_id", "start_time"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status_id: Mapped[int] = mapped_column(ForeignKey("order_statuses.id"), index=True)
    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    expected_return_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actual_return_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    deposit_type: Mapped[str] = mapped_column(String(30), nullable=False, server_default="cash")

    client: Mapped["Client"] = relationship(back_populates="rental_orders")
    employee: Mapped["User"] = relationship(
        back_populates="processed_orders",
        foreign_keys=[employee_id],
    )
    status: Mapped["OrderStatus"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
