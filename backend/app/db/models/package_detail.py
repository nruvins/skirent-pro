from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.equipment_unit import EquipmentUnit


class PackageDetail(Base):
    __tablename__ = "package_details"

    package_id: Mapped[int] = mapped_column(
        ForeignKey("equipment_units.id", ondelete="CASCADE"),
        primary_key=True,
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("equipment_units.id", ondelete="CASCADE"),
        primary_key=True,
    )
    is_optional: Mapped[bool] = mapped_column(Boolean, default=False)

    package: Mapped["EquipmentUnit"] = relationship(
        back_populates="package_items",
        foreign_keys=[package_id],
    )
    item: Mapped["EquipmentUnit"] = relationship(
        back_populates="included_in_packages",
        foreign_keys=[item_id],
    )

