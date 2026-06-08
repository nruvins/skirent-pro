from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.role import Role
from app.db.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, user_id: int) -> User | None:
        return (
            await self.session.execute(
                select(User).options(selectinload(User.role)).where(User.id == user_id)
            )
        ).scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        return (
            await self.session.execute(
                select(User).options(selectinload(User.role)).where(User.username == username)
            )
        ).scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        return (
            await self.session.execute(
                select(User).options(selectinload(User.role)).where(User.email == email)
            )
        ).scalar_one_or_none()

    async def get_role_by_name(self, role_name: str) -> Role | None:
        return (
            await self.session.execute(select(Role).where(Role.role_name == role_name))
        ).scalar_one_or_none()

    async def list_users(self) -> list[User]:
        return list(
            (
                await self.session.execute(
                    select(User).options(selectinload(User.role)).order_by(User.id.desc())
                )
            ).scalars()
        )

    async def create_user(self, user: User) -> User:
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user, attribute_names=["role"])
        return user

