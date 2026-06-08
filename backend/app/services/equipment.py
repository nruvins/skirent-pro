from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.equipment_category import EquipmentCategory
from app.db.models.equipment_unit import EquipmentStatus, EquipmentUnit
from app.repositories.equipment import EquipmentRepository
from app.schemas.equipment import (
    EquipmentCategoryCreate,
    EquipmentUnitCreate,
    EquipmentUnitUpdate,
)


class EquipmentService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = EquipmentRepository(session)

    async def create_category(self, payload: EquipmentCategoryCreate) -> EquipmentCategory:
        if payload.parent_id is not None:
            parent = await self.repository.get_category(payload.parent_id)
            if parent is None:
                raise ValueError("Parent category not found")

        category = EquipmentCategory(name=payload.name, parent_id=payload.parent_id)
        created = await self.repository.create_category(category)
        await self.session.commit()
        return created

    async def list_categories(self) -> list[EquipmentCategory]:
        return await self.repository.list_categories()

    async def create_equipment(self, payload: EquipmentUnitCreate) -> EquipmentUnit:
        category = await self.repository.get_category(payload.category_id)
        if category is None:
            raise ValueError("Category not found")

        unit = EquipmentUnit(
            category_id=payload.category_id,
            name=payload.name,
            brand_model=payload.brand_model,
            size=payload.size,
            rental_cost=payload.rental_cost,
            current_status=payload.current_status,
            technical_condition=payload.technical_condition,
            is_package=payload.is_package,
        )
        created = await self.repository.create_equipment(unit)
        await self.session.commit()
        return created

    async def list_equipment(
        self,
        *,
        category_id: int | None = None,
        status: EquipmentStatus | None = None,
        search: str | None = None,
    ) -> list[EquipmentUnit]:
        return await self.repository.list_equipment(
            category_id=category_id,
            status=status,
            search=search,
        )

    async def get_equipment(self, equipment_id: int) -> EquipmentUnit:
        equipment = await self.repository.get_equipment(equipment_id)
        if equipment is None:
            raise ValueError("Equipment not found")
        return equipment

    async def update_equipment(self, equipment_id: int, payload: EquipmentUnitUpdate) -> EquipmentUnit:
        equipment = await self.repository.get_equipment(equipment_id)
        if equipment is None:
            raise ValueError("Equipment not found")

        updates = payload.model_dump(exclude_none=True)
        if "category_id" in updates:
            category = await self.repository.get_category(updates["category_id"])
            if category is None:
                raise ValueError("Category not found")

        for field, value in updates.items():
            setattr(equipment, field, value)

        await self.session.commit()
        await self.session.refresh(equipment)
        return equipment

    async def delete_equipment(self, equipment_id: int) -> None:
        equipment = await self.repository.get_equipment(equipment_id)
        if equipment is None:
            raise ValueError("Спорядження не знайдено")

        if equipment.current_status in (EquipmentStatus.issued, EquipmentStatus.reserved):
            raise ValueError("Не можна видалити спорядження зі статусом 'В оренді' або 'Резерв'.")

        if await self.repository.has_order_items(equipment_id):
            raise ValueError("Не можна видалити спорядження, яке вже використано в замовленнях.")

        if await self.repository.has_package_links(equipment_id):
            raise ValueError("Не можна видалити спорядження, що входить до комплекту.")

        if await self.repository.has_maintenance_records(equipment_id):
            raise ValueError("Не можна видалити спорядження з історією ремонту.")

        await self.repository.delete_equipment(equipment)
        await self.session.commit()
