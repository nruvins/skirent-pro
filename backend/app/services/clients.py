from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.client import Client
from app.repositories.clients import ClientRepository
from app.repositories.users import UserRepository
from app.schemas.client import ClientCreate


class ClientService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ClientRepository(session)
        self.user_repository = UserRepository(session)

    async def create_client(self, payload: ClientCreate) -> Client:
        if payload.user_id is not None:
            user = await self.user_repository.get_by_id(payload.user_id)
            if user is None:
                raise ValueError("Linked user not found")

        client = Client(
            user_id=payload.user_id,
            first_name=payload.first_name,
            last_name=payload.last_name,
            phone_number=payload.phone_number,
            document_number=payload.document_number,
            address=payload.address,
        )
        created = await self.repository.create(client)
        await self.session.commit()
        return created

    async def list_clients(self) -> list[Client]:
        return await self.repository.list_all()

    async def delete_client(self, client_id: int) -> None:
        client = await self.repository.get(client_id)
        if client is None:
            raise ValueError("Клієнта не знайдено")

        if await self.repository.has_orders(client_id):
            raise ValueError("Не можна видалити клієнта, у якого є замовлення.")

        await self.repository.delete(client)
        await self.session.commit()
