from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class MaintenanceCreate(BaseModel):
    equipment_id: int
    maintenance_type: str = Field(min_length=2, max_length=100)
    description: str | None = None
    cost: Decimal = Field(default=Decimal("0.00"), ge=0)


class MaintenanceRead(BaseModel):
    id: int
    equipment_id: int
    employee_id: int | None
    service_date: datetime
    maintenance_type: str
    description: str | None
    cost: Decimal

    model_config = {"from_attributes": True}

