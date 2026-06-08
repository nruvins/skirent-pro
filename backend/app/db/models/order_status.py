from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.rental_order import RentalOrder


class OrderStatus(Base):
    __tablename__ = "order_statuses"

    id: Mapped[int] = mapped_column(primary_key=True)
    status_name: Mapped[str] = mapped_column(String(50), unique=True, index=True)

    orders: Mapped[list["RentalOrder"]] = relationship(back_populates="status")

