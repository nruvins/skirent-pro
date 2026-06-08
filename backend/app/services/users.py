from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.db.models.user import User
from app.repositories.users import UserRepository
from app.schemas.user import UserCreate


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = UserRepository(session)

    async def list_users(self) -> list[User]:
        return await self.repository.list_users()

    async def create_user(self, payload: UserCreate) -> User:
        if await self.repository.get_by_email(payload.email):
            raise ValueError("Email already in use")
        if await self.repository.get_by_username(payload.username):
            raise ValueError("Username already in use")

        role = await self.repository.get_role_by_name(payload.role_name)
        if role is None:
            raise ValueError(f"Role '{payload.role_name}' not found")

        user = User(
            email=payload.email,
            username=payload.username,
            hashed_password=get_password_hash(payload.password),
            role_id=role.id,
            is_active=True,
        )
        created = await self.repository.create_user(user)
        await self.session.commit()
        return created

