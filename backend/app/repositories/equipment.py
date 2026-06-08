from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.equipment_category import EquipmentCategory
from app.db.models.maintenance_history import MaintenanceHistory
from app.db.models.equipment_unit import EquipmentStatus, EquipmentUnit
from app.db.models.order_item import OrderItem
from app.db.models.package_detail import PackageDetail


class EquipmentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_category(self, category: EquipmentCategory) -> EquipmentCategory:
        self.session.add(category)
        await self.session.flush()
        return category

    async def get_category(self, category_id: int) -> EquipmentCategory | None:
        return (
            await self.session.execute(
                select(EquipmentCategory).where(EquipmentCategory.id == category_id)
            )
        ).scalar_one_or_none()

    async def list_categories(self) -> list[EquipmentCategory]:
        return list(
            (
                await self.session.execute(
                    select(EquipmentCategory).order_by(EquipmentCategory.name.asc())
                )
            ).scalars()
        )

    async def create_equipment(self, unit: EquipmentUnit) -> EquipmentUnit:
        self.session.add(unit)
        await self.session.flush()
        return unit

    async def get_equipment(self, equipment_id: int) -> EquipmentUnit | None:
        return (
            await self.session.execute(
                select(EquipmentUnit)
                .options(selectinload(EquipmentUnit.category))
                .where(EquipmentUnit.id == equipment_id)
            )
        ).scalar_one_or_none()

    async def list_equipment(
        self,
        *,
        category_id: int | None = None,
        status: EquipmentStatus | None = None,
        search: str | None = None,
    ) -> list[EquipmentUnit]:
        query = select(EquipmentUnit).options(selectinload(EquipmentUnit.category))
        if category_id is not None:
            query = query.where(EquipmentUnit.category_id == category_id)
        if status is not None:
            query = query.where(EquipmentUnit.current_status == status)
        if search:
            like_value = f"%{search.lower()}%"
            query = query.where(
                (EquipmentUnit.name.ilike(like_value))
                | (EquipmentUnit.brand_model.ilike(like_value))
            )

        return list((await self.session.execute(query.order_by(EquipmentUnit.id.desc()))).scalars())

    async def list_by_ids(self, ids: list[int]) -> list[EquipmentUnit]:
        if not ids:
            return []
        return list(
            (
                await self.session.execute(select(EquipmentUnit).where(EquipmentUnit.id.in_(ids)))
            ).scalars()
        )

    async def has_order_items(self, equipment_id: int) -> bool:
        count = (
            await self.session.execute(
                select(func.count(OrderItem.id)).where(OrderItem.equipment_id == equipment_id)
            )
        ).scalar_one()
        return count > 0

    async def has_maintenance_records(self, equipment_id: int) -> bool:
        count = (
            await self.session.execute(
                select(func.count(MaintenanceHistory.id)).where(
                    MaintenanceHistory.equipment_id == equipment_id
                )
            )
        ).scalar_one()
        return count > 0

    async def has_package_links(self, equipment_id: int) -> bool:
        count = (
            await self.session.execute(
                select(func.count(PackageDetail.package_id)).where(
                    or_(
                        PackageDetail.package_id == equipment_id,
                        PackageDetail.item_id == equipment_id,
                    )
                )
            )
        ).scalar_one()
        return count > 0

    async def delete_equipment(self, unit: EquipmentUnit) -> None:
        await self.session.delete(unit)
