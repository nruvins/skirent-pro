from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

DepositType = Literal["cash", "passport", "driver_license"]


class OrderCreateItem(BaseModel):
    equipment_id: int
    discount_applied: Decimal = Field(default=Decimal("0.00"), ge=0)


class OrderCreate(BaseModel):
    client_id: int
    expected_return_time: datetime
    items: list[OrderCreateItem] = Field(min_length=1)
    deposit_type: DepositType = "cash"


class OrderTransitionRequest(BaseModel):
    new_status: str


class OrderItemRead(BaseModel):
    id: int
    equipment_id: int
    locked_price: Decimal
    discount_applied: Decimal

    model_config = {"from_attributes": True}


class OrderStatusRead(BaseModel):
    id: int
    status_name: str

    model_config = {"from_attributes": True}


class RentalOrderRead(BaseModel):
    id: int
    client_id: int
    employee_id: int
    deposit_type: DepositType
    status: OrderStatusRead
    start_time: datetime
    expected_return_time: datetime
    actual_return_time: datetime | None
    total_amount: Decimal
    items: list[OrderItemRead]

    model_config = {"from_attributes": True}
