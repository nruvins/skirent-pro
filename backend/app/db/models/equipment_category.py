from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.equipment_unit import EquipmentUnit


class EquipmentCategory(Base):
    __tablename__ = "equipment_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("equipment_categories.id"),
        nullable=True,
        index=True,
    )

    parent: Mapped["EquipmentCategory | None"] = relationship(
        "EquipmentCategory",
        remote_side="EquipmentCategory.id",
        back_populates="children",
    )
    children: Mapped[list["EquipmentCategory"]] = relationship(
        back_populates="parent",
    )
    equipment_units: Mapped[list["EquipmentUnit"]] = relationship(
        back_populates="category",
    )

