from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.equipment_unit import EquipmentStatus
from app.db.models.maintenance_history import MaintenanceHistory
from app.repositories.equipment import EquipmentRepository
from app.repositories.maintenance import MaintenanceRepository
from app.schemas.maintenance import MaintenanceCreate


class MaintenanceService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = MaintenanceRepository(session)
        self.equipment_repository = EquipmentRepository(session)

    async def create_record(self, payload: MaintenanceCreate, employee_id: int | None) -> MaintenanceHistory:
        equipment = await self.equipment_repository.get_equipment(payload.equipment_id)
        if equipment is None:
            raise ValueError("Equipment not found")

        record = MaintenanceHistory(
            equipment_id=payload.equipment_id,
            employee_id=employee_id,
            maintenance_type=payload.maintenance_type,
            description=payload.description,
            cost=payload.cost,
        )
        created = await self.repository.create(record)
        equipment.current_status = EquipmentStatus.maintenance

        await self.session.commit()
        return created

    async def list_records(self, equipment_id: int) -> list[MaintenanceHistory]:
        return await self.repository.list_for_equipment(equipment_id)

