from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.client import Client
    from app.db.models.maintenance_history import MaintenanceHistory
    from app.db.models.rental_order import RentalOrder
    from app.db.models.role import Role


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    role: Mapped["Role"] = relationship(back_populates="users")
    client_profile: Mapped["Client | None"] = relationship(
        back_populates="user",
        uselist=False,
    )
    processed_orders: Mapped[list["RentalOrder"]] = relationship(
        back_populates="employee",
        foreign_keys="RentalOrder.employee_id",
    )
    maintenance_actions: Mapped[list["MaintenanceHistory"]] = relationship(
        back_populates="employee",
        foreign_keys="MaintenanceHistory.employee_id",
    )

