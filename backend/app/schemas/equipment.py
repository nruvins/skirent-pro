from decimal import Decimal

from pydantic import BaseModel, Field

from app.db.models.equipment_unit import EquipmentStatus


class EquipmentCategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    parent_id: int | None = None


class EquipmentCategoryRead(BaseModel):
    id: int
    name: str
    parent_id: int | None = None

    model_config = {"from_attributes": True}


class EquipmentUnitCreate(BaseModel):
    category_id: int
    name: str = Field(min_length=2, max_length=120)
    brand_model: str = Field(min_length=2, max_length=120)
    size: str | None = Field(default=None, max_length=40)
    rental_cost: Decimal = Field(gt=0)
    technical_condition: str = Field(default="good", max_length=120)
    is_package: bool = False
    current_status: EquipmentStatus = EquipmentStatus.available


class EquipmentUnitUpdate(BaseModel):
    category_id: int | None = None
    name: str | None = Field(default=None, min_length=2, max_length=120)
    brand_model: str | None = Field(default=None, min_length=2, max_length=120)
    size: str | None = Field(default=None, max_length=40)
    rental_cost: Decimal | None = Field(default=None, gt=0)
    technical_condition: str | None = Field(default=None, max_length=120)
    is_package: bool | None = None
    current_status: EquipmentStatus | None = None


class EquipmentUnitRead(BaseModel):
    id: int
    category_id: int
    name: str
    brand_model: str
    size: str | None
    rental_cost: Decimal
    current_status: EquipmentStatus
    technical_condition: str
    is_package: bool

    model_config = {"from_attributes": True}

