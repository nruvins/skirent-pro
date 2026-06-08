from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.models.equipment_category import EquipmentCategory
from app.db.models.equipment_unit import EquipmentUnit
from app.db.models.order_status import OrderStatus
from app.db.models.role import Role
from app.db.models.user import User

DEFAULT_ROLES: Sequence[tuple[str, str]] = (
    ("admin", "System administrator"),
    ("employee", "Rental point employee"),
    ("client", "Customer"),
)

DEFAULT_ORDER_STATUSES: Sequence[str] = (
    "created",
    "confirmed",
    "issued",
    "returned",
    "canceled",
    "overdue",
)

MIN_RENTAL_COSTS_BY_CATEGORY: dict[str, Decimal] = {
    "лижі": Decimal("250"),
    "skis": Decimal("250"),
    "ski": Decimal("250"),
    "сноуборди": Decimal("250"),
    "snowboards": Decimal("250"),
    "snowboard": Decimal("250"),
    "шоломи": Decimal("50"),
    "helmets": Decimal("50"),
    "helmet": Decimal("50"),
    "черевики": Decimal("150"),
    "boots": Decimal("150"),
    "boot": Decimal("150"),
}


async def seed_reference_data(session: AsyncSession) -> None:
    existing_roles = (await session.execute(select(Role))).scalars().all()
    if not existing_roles:
        for role_name, description in DEFAULT_ROLES:
            session.add(Role(role_name=role_name, description=description))
        await session.flush()

    existing_statuses = (await session.execute(select(OrderStatus))).scalars().all()
    if not existing_statuses:
        for status in DEFAULT_ORDER_STATUSES:
            session.add(OrderStatus(status_name=status))

    await session.flush()

    admin_exists = (
        await session.execute(select(User).where(User.username == settings.first_admin_username))
    ).scalar_one_or_none()
    if not admin_exists:
        admin_role = (
            await session.execute(select(Role).where(Role.role_name == "admin"))
        ).scalar_one()
        session.add(
            User(
                email=settings.first_admin_email,
                username=settings.first_admin_username,
                hashed_password=get_password_hash(settings.first_admin_password),
                role_id=admin_role.id,
                is_active=True,
            )
        )

    ski_category_ua = (
        await session.execute(select(EquipmentCategory).where(EquipmentCategory.name == "Лижі"))
    ).scalar_one_or_none()
    ski_category_en = (
        await session.execute(select(EquipmentCategory).where(EquipmentCategory.name == "Skis"))
    ).scalar_one_or_none()
    if ski_category_ua is None and ski_category_en is None:
        session.add(EquipmentCategory(name="Лижі"))
    elif ski_category_ua is None and ski_category_en is not None:
        ski_category_en.name = "Лижі"

    equipment_rows = (
        await session.execute(
            select(EquipmentUnit, EquipmentCategory.name).join(
                EquipmentCategory, EquipmentUnit.category_id == EquipmentCategory.id
            )
        )
    ).all()
    for unit, category_name in equipment_rows:
        min_cost = MIN_RENTAL_COSTS_BY_CATEGORY.get(category_name.strip().lower())
        if min_cost is None:
            continue
        if unit.rental_cost < min_cost:
            unit.rental_cost = min_cost

    await session.commit()
