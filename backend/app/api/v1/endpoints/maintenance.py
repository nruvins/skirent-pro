from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, SessionDep, require_roles
from app.db.models.user import User
from app.schemas.maintenance import MaintenanceCreate, MaintenanceRead
from app.services.maintenance import MaintenanceService

router = APIRouter()
StaffUser = Annotated[User, Depends(require_roles("admin", "employee"))]


@router.post("/", response_model=MaintenanceRead, status_code=status.HTTP_201_CREATED)
async def create_record(
    payload: MaintenanceCreate,
    current_user: StaffUser,
    session: SessionDep,
) -> MaintenanceRead:
    service = MaintenanceService(session)
    try:
        record = await service.create_record(payload, employee_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MaintenanceRead.model_validate(record)


@router.get("/equipment/{equipment_id}", response_model=list[MaintenanceRead])
async def list_records(
    equipment_id: int,
    _: StaffUser,
    session: SessionDep,
) -> list[MaintenanceRead]:
    service = MaintenanceService(session)
    records = await service.list_records(equipment_id)
    return [MaintenanceRead.model_validate(record) for record in records]
