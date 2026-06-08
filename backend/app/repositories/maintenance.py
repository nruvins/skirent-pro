from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.maintenance_history import MaintenanceHistory


class MaintenanceRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, record: MaintenanceHistory) -> MaintenanceHistory:
        self.session.add(record)
        await self.session.flush()
        return record

    async def list_for_equipment(self, equipment_id: int) -> list[MaintenanceHistory]:
        return list(
            (
                await self.session.execute(
                    select(MaintenanceHistory)
                    .where(MaintenanceHistory.equipment_id == equipment_id)
                    .order_by(MaintenanceHistory.service_date.desc())
                )
            ).scalars()
        )

