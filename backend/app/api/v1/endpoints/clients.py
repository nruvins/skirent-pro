from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.deps import CurrentUser, SessionDep, require_roles
from app.db.models.user import User
from app.schemas.client import ClientCreate, ClientRead
from app.services.clients import ClientService

router = APIRouter()
StaffUser = Annotated[User, Depends(require_roles("admin", "employee"))]


@router.post("/", response_model=ClientRead, status_code=status.HTTP_201_CREATED)
async def create_client(payload: ClientCreate, _: StaffUser, session: SessionDep) -> ClientRead:
    service = ClientService(session)
    try:
        client = await service.create_client(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return ClientRead.model_validate(client)


@router.get("/", response_model=list[ClientRead])
async def list_clients(_: StaffUser, session: SessionDep) -> list[ClientRead]:
    service = ClientService(session)
    clients = await service.list_clients()
    return [ClientRead.model_validate(client) for client in clients]


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_client(client_id: int, _: StaffUser, session: SessionDep) -> Response:
    service = ClientService(session)
    try:
        await service.delete_client(client_id)
    except ValueError as exc:
        detail = str(exc)
        if detail == "Клієнта не знайдено":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
