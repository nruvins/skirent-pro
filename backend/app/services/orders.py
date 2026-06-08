import math
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.equipment_unit import EquipmentStatus
from app.db.models.order_item import OrderItem
from app.db.models.rental_order import RentalOrder
from app.repositories.equipment import EquipmentRepository
from app.repositories.orders import OrderRepository
from app.schemas.order import OrderCreate

ORDER_TRANSITIONS: dict[str, set[str]] = {
    "created": {"confirmed", "canceled"},
    "confirmed": {"issued", "canceled"},
    "issued": {"returned", "overdue"},
    "overdue": {"returned"},
    "returned": set(),
    "canceled": set(),
}


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.order_repository = OrderRepository(session)
        self.equipment_repository = EquipmentRepository(session)

    async def create_order(self, payload: OrderCreate, employee_id: int) -> RentalOrder:
        now = datetime.now(timezone.utc)
        expected_return_utc = self._normalize_utc_datetime(payload.expected_return_time)
        if expected_return_utc <= now:
            raise ValueError("Expected return time must be in the future")
        rental_days = max(1, math.ceil((expected_return_utc - now).total_seconds() / 86400))

        created_status = await self.order_repository.get_status_by_name("created")
        if created_status is None:
            raise ValueError("Order status 'created' is missing")

        requested_ids = [item.equipment_id for item in payload.items]
        equipment_list = await self.equipment_repository.list_by_ids(requested_ids)
        if len(equipment_list) != len(set(requested_ids)):
            raise ValueError("Some equipment items were not found")

        equipment_map = {item.id: item for item in equipment_list}
        order_items: list[OrderItem] = []
        total = Decimal("0.00")

        for requested_item in payload.items:
            equipment = equipment_map[requested_item.equipment_id]
            if equipment.current_status != EquipmentStatus.available:
                raise ValueError(f"Equipment #{equipment.id} is not available")

            final_price = equipment.rental_cost - requested_item.discount_applied
            if final_price < 0:
                raise ValueError("Discount cannot exceed rental price")

            order_items.append(
                OrderItem(
                    equipment_id=equipment.id,
                    locked_price=equipment.rental_cost,
                    discount_applied=requested_item.discount_applied,
                )
            )
            total += final_price * Decimal(rental_days)
            equipment.current_status = EquipmentStatus.reserved

        order = RentalOrder(
            client_id=payload.client_id,
            employee_id=employee_id,
            status_id=created_status.id,
            expected_return_time=expected_return_utc,
            total_amount=total,
            deposit_type=payload.deposit_type,
            items=order_items,
        )
        created = await self.order_repository.create_order(order)
        await self.session.commit()
        refreshed = await self.order_repository.get_order(created.id)
        if refreshed is None:
            raise ValueError("Failed to create order")
        return refreshed

    async def transition_order(self, order_id: int, new_status: str) -> RentalOrder:
        order = await self.order_repository.get_order(order_id)
        if order is None:
            raise ValueError("Order not found")

        current_status = order.status.status_name
        allowed_targets = ORDER_TRANSITIONS.get(current_status, set())
        if new_status not in allowed_targets:
            raise ValueError(f"Transition {current_status} -> {new_status} is not allowed")

        status = await self.order_repository.get_status_by_name(new_status)
        if status is None:
            raise ValueError(f"Order status '{new_status}' not found")

        if new_status == "issued":
            for item in order.items:
                equipment = await self.equipment_repository.get_equipment(item.equipment_id)
                if equipment is None:
                    raise ValueError(f"Equipment #{item.equipment_id} not found")
                equipment.current_status = EquipmentStatus.issued

        if new_status in {"returned", "canceled"}:
            now = datetime.now(timezone.utc)
            if new_status == "returned":
                order.actual_return_time = now
                penalty = self._calculate_overdue_penalty(order.expected_return_time, now, order.total_amount)
                order.total_amount += penalty

            for item in order.items:
                equipment = await self.equipment_repository.get_equipment(item.equipment_id)
                if equipment is None:
                    raise ValueError(f"Equipment #{item.equipment_id} not found")
                equipment.current_status = EquipmentStatus.available

        if new_status == "overdue":
            for item in order.items:
                equipment = await self.equipment_repository.get_equipment(item.equipment_id)
                if equipment is None:
                    raise ValueError(f"Equipment #{item.equipment_id} not found")
                equipment.current_status = EquipmentStatus.issued

        order.status_id = status.id
        await self.session.commit()
        refreshed = await self.order_repository.get_order(order.id)
        if refreshed is None:
            raise ValueError("Failed to update order")
        return refreshed

    async def get_order(self, order_id: int) -> RentalOrder:
        order = await self.order_repository.get_order(order_id)
        if order is None:
            raise ValueError("Order not found")
        return order

    async def list_orders(self) -> list[RentalOrder]:
        return await self.order_repository.list_orders()

    @staticmethod
    def _calculate_overdue_penalty(expected: datetime, actual: datetime, base_amount: Decimal) -> Decimal:
        expected_utc = OrderService._normalize_utc_datetime(expected)
        actual_utc = OrderService._normalize_utc_datetime(actual)

        if actual_utc <= expected_utc:
            return Decimal("0.00")

        delay_days = math.ceil((actual_utc - expected_utc).total_seconds() / 86400)
        penalty_rate = Decimal("0.10")
        penalty = base_amount * penalty_rate * Decimal(delay_days)
        return penalty.quantize(Decimal("0.01"))

    @staticmethod
    def _normalize_utc_datetime(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
