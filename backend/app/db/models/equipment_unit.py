from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.equipment_category import EquipmentCategory
    from app.db.models.maintenance_history import MaintenanceHistory
    from app.db.models.order_item import OrderItem
    from app.db.models.package_detail import PackageDetail


class EquipmentStatus(str, Enum):
    available = "available"
    reserved = "reserved"
    issued = "issued"
    maintenance = "maintenance"


class EquipmentUnit(Base):
    __tablename__ = "equipment_units"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("equipment_categories.id"), index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    brand_model: Mapped[str] = mapped_column(String(120), index=True)
    size: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    rental_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    current_status: Mapped[EquipmentStatus] = mapped_column(
        SAEnum(EquipmentStatus, name="equipment_status"),
        default=EquipmentStatus.available,
        index=True,
    )
    technical_condition: Mapped[str] = mapped_column(String(120), default="good")
    is_package: Mapped[bool] = mapped_column(default=False)

    category: Mapped["EquipmentCategory"] = relationship(back_populates="equipment_units")
    package_items: Mapped[list["PackageDetail"]] = relationship(
        back_populates="package",
        foreign_keys="PackageDetail.package_id",
        cascade="all, delete-orphan",
    )
    included_in_packages: Mapped[list["PackageDetail"]] = relationship(
        back_populates="item",
        foreign_keys="PackageDetail.item_id",
        cascade="all, delete-orphan",
    )
    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="equipment")
    maintenance_records: Mapped[list["MaintenanceHistory"]] = relationship(
        back_populates="equipment"
    )

