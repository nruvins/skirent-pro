from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import CurrentUser, SessionDep, require_roles
from app.db.models.user import User
from app.db.models.equipment_unit import EquipmentStatus
from app.schemas.equipment import (
    EquipmentCategoryCreate,
    EquipmentCategoryRead,
    EquipmentUnitCreate,
    EquipmentUnitRead,
    EquipmentUnitUpdate,
)
from app.services.equipment import EquipmentService

router = APIRouter()
StaffUser = Annotated[User, Depends(require_roles("admin", "employee"))]


@router.post(
    "/categories",
    response_model=EquipmentCategoryRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    payload: EquipmentCategoryCreate,
    _: StaffUser,
    session: SessionDep,
) -> EquipmentCategoryRead:
    service = EquipmentService(session)
    try:
        category = await service.create_category(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return EquipmentCategoryRead.model_validate(category)


@router.get("/categories", response_model=list[EquipmentCategoryRead])
async def list_categories(_: CurrentUser, session: SessionDep) -> list[EquipmentCategoryRead]:
    service = EquipmentService(session)
    categories = await service.list_categories()
    return [EquipmentCategoryRead.model_validate(category) for category in categories]


@router.post("/", response_model=EquipmentUnitRead, status_code=status.HTTP_201_CREATED)
async def create_equipment(payload: EquipmentUnitCreate, _: StaffUser, session: SessionDep) -> EquipmentUnitRead:
    service = EquipmentService(session)
    try:
        equipment = await service.create_equipment(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return EquipmentUnitRead.model_validate(equipment)


@router.get("/", response_model=list[EquipmentUnitRead])
async def list_equipment(
    _: CurrentUser,
    session: SessionDep,
    category_id: int | None = Query(default=None),
    status_filter: EquipmentStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
) -> list[EquipmentUnitRead]:
    service = EquipmentService(session)
    equipment = await service.list_equipment(
        category_id=category_id,
        status=status_filter,
        search=search,
    )
    return [EquipmentUnitRead.model_validate(unit) for unit in equipment]


@router.get("/{equipment_id}", response_model=EquipmentUnitRead)
async def get_equipment(equipment_id: int, _: CurrentUser, session: SessionDep) -> EquipmentUnitRead:
    service = EquipmentService(session)
    try:
        equipment = await service.get_equipment(equipment_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return EquipmentUnitRead.model_validate(equipment)


@router.patch("/{equipment_id}", response_model=EquipmentUnitRead)
async def update_equipment(
    equipment_id: int,
    payload: EquipmentUnitUpdate,
    _: StaffUser,
    session: SessionDep,
) -> EquipmentUnitRead:
    service = EquipmentService(session)
    try:
        equipment = await service.update_equipment(equipment_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return EquipmentUnitRead.model_validate(equipment)


@router.delete("/{equipment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_equipment(
    equipment_id: int,
    _: StaffUser,
    session: SessionDep,
) -> Response:
    service = EquipmentService(session)
    try:
        await service.delete_equipment(equipment_id)
    except ValueError as exc:
        detail = str(exc)
        if detail == "Спорядження не знайдено":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
