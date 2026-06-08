from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.schemas.auth import (
    GoogleAuthConfigResponse,
    GoogleEmailLoginRequest,
    GoogleLoginRequest,
    RegisterRequest,
    Token,
)
from app.schemas.user import UserRead
from app.services.auth import AuthService

router = APIRouter()


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, session: SessionDep) -> UserRead:
    service = AuthService(session)
    try:
        user = await service.register(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return UserRead.model_validate(user)


@router.post("/login", response_model=Token)
async def login(
    session: SessionDep,
    form_data: OAuth2PasswordRequestForm = Depends(),
) -> Token:
    service = AuthService(session)
    user = await service.authenticate(form_data.username, form_data.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect username or password")
    return service.build_token(user)


@router.post("/google", response_model=Token)
async def google_login(payload: GoogleLoginRequest, session: SessionDep) -> Token:
    service = AuthService(session)
    try:
        user = await service.authenticate_google(payload.credential)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return service.build_token(user)


@router.post("/google/email", response_model=Token)
async def google_email_login(payload: GoogleEmailLoginRequest, session: SessionDep) -> Token:
    service = AuthService(session)
    try:
        user = await service.authenticate_google_email(payload.email)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return service.build_token(user)


@router.get("/google/config", response_model=GoogleAuthConfigResponse)
async def google_config() -> GoogleAuthConfigResponse:
    client_id = settings.google_client_id.strip()
    if not client_id:
        return GoogleAuthConfigResponse(enabled=False, client_id=None)
    return GoogleAuthConfigResponse(enabled=True, client_id=client_id)


@router.get("/me", response_model=UserRead)
async def me(current_user: CurrentUser) -> UserRead:
    return UserRead.model_validate(current_user)
