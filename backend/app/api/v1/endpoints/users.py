from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, SessionDep, require_roles
from app.db.models.user import User
from app.schemas.user import UserCreate, UserRead
from app.services.users import UserService

router = APIRouter()
AdminUser = Annotated[User, Depends(require_roles("admin"))]


@router.get("/", response_model=list[UserRead])
async def list_users(_: AdminUser, session: SessionDep) -> list[UserRead]:
    service = UserService(session)
    users = await service.list_users()
    return [UserRead.model_validate(user) for user in users]


@router.post("/", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(payload: UserCreate, _: AdminUser, session: SessionDep) -> UserRead:
    service = UserService(session)
    try:
        user = await service.create_user(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return UserRead.model_validate(user)
