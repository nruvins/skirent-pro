from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.db.models.order_status import OrderStatus
from app.db.models.rental_order import RentalOrder


class OrderRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_status_by_name(self, status_name: str) -> OrderStatus | None:
        return (
            await self.session.execute(
                select(OrderStatus).where(OrderStatus.status_name == status_name)
            )
        ).scalar_one_or_none()

    async def create_order(self, order: RentalOrder) -> RentalOrder:
        self.session.add(order)
        await self.session.flush()
        return order

    async def get_order(self, order_id: int) -> RentalOrder | None:
        return (
            await self.session.execute(
                select(RentalOrder)
                .execution_options(populate_existing=True)
                .options(
                    joinedload(RentalOrder.status),
                    selectinload(RentalOrder.items),
                )
                .where(RentalOrder.id == order_id)
            )
        ).scalar_one_or_none()

    async def list_orders(self) -> list[RentalOrder]:
        return list(
            (
                await self.session.execute(
                    select(RentalOrder)
                    .execution_options(populate_existing=True)
                    .options(joinedload(RentalOrder.status), selectinload(RentalOrder.items))
                    .order_by(RentalOrder.id.desc())
                )
            ).scalars()
        )
