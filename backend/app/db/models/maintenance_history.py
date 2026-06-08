from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.equipment_unit import EquipmentUnit
    from app.db.models.user import User


class MaintenanceHistory(Base):
    __tablename__ = "maintenance_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment_units.id"), index=True)
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    service_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    maintenance_type: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))

    equipment: Mapped["EquipmentUnit"] = relationship(back_populates="maintenance_records")
    employee: Mapped["User | None"] = relationship(
        back_populates="maintenance_actions",
        foreign_keys=[employee_id],
    )

