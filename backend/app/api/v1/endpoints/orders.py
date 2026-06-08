from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import CurrentUser, SessionDep, require_roles
from app.db.models.user import User
from app.schemas.order import OrderCreate, OrderTransitionRequest, RentalOrderRead
from app.services.orders import OrderService

router = APIRouter()
StaffUser = Annotated[User, Depends(require_roles("admin", "employee"))]


@router.post("/", response_model=RentalOrderRead, status_code=status.HTTP_201_CREATED)
async def create_order(payload: OrderCreate, current_user: StaffUser, session: SessionDep) -> RentalOrderRead:
    service = OrderService(session)
    try:
        order = await service.create_order(payload, employee_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return RentalOrderRead.model_validate(order)


@router.get("/", response_model=list[RentalOrderRead])
async def list_orders(_: StaffUser, session: SessionDep) -> list[RentalOrderRead]:
    service = OrderService(session)
    orders = await service.list_orders()
    return [RentalOrderRead.model_validate(order) for order in orders]


@router.get("/{order_id}", response_model=RentalOrderRead)
async def get_order(order_id: int, _: StaffUser, session: SessionDep) -> RentalOrderRead:
    service = OrderService(session)
    try:
        order = await service.get_order(order_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return RentalOrderRead.model_validate(order)


@router.post("/{order_id}/transition", response_model=RentalOrderRead)
async def transition_order(
    order_id: int,
    payload: OrderTransitionRequest,
    _: StaffUser,
    session: SessionDep,
) -> RentalOrderRead:
    service = OrderService(session)
    try:
        order = await service.transition_order(order_id, payload.new_status)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return RentalOrderRead.model_validate(order)
