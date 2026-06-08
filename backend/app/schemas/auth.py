from pydantic import BaseModel, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(BaseModel):
    email: str
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    role_name: str = "client"


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=20, max_length=8192)


class GoogleEmailLoginRequest(BaseModel):
    email: str = Field(min_length=6, max_length=255)


class GoogleAuthConfigResponse(BaseModel):
    enabled: bool
    client_id: str | None = None


class TokenPayload(BaseModel):
    sub: str | None = None
    exp: int | None = None
