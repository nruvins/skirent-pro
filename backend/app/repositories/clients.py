from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.client import Client
from app.db.models.rental_order import RentalOrder


class ClientRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, client: Client) -> Client:
        self.session.add(client)
        await self.session.flush()
        return client

    async def get(self, client_id: int) -> Client | None:
        return (
            await self.session.execute(
                select(Client).options(selectinload(Client.user)).where(Client.id == client_id)
            )
        ).scalar_one_or_none()

    async def list_all(self) -> list[Client]:
        return list(
            (
                await self.session.execute(
                    select(Client).options(selectinload(Client.user)).order_by(Client.id.desc())
                )
            ).scalars()
        )

    async def has_orders(self, client_id: int) -> bool:
        count = (
            await self.session.execute(
                select(func.count(RentalOrder.id)).where(RentalOrder.client_id == client_id)
            )
        ).scalar_one()
        return count > 0

    async def delete(self, client: Client) -> None:
        await self.session.delete(client)
