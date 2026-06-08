from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.equipment_unit import EquipmentUnit
    from app.db.models.rental_order import RentalOrder


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("rental_orders.id", ondelete="CASCADE"),
        index=True,
    )
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment_units.id"), index=True)
    locked_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    discount_applied: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))

    order: Mapped["RentalOrder"] = relationship(back_populates="items")
    equipment: Mapped["EquipmentUnit"] = relationship(back_populates="order_items")

