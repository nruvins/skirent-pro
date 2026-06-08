from datetime import datetime

from pydantic import BaseModel, Field


class RoleRead(BaseModel):
    id: int
    role_name: str
    description: str | None = None

    model_config = {"from_attributes": True}


class UserCreate(BaseModel):
    email: str
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    role_name: str = "client"


class UserRead(BaseModel):
    id: int
    email: str
    username: str
    is_active: bool
    created_at: datetime
    role: RoleRead

    model_config = {"from_attributes": True}

