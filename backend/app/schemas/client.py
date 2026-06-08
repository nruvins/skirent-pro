from pydantic import BaseModel, Field


class ClientCreate(BaseModel):
    user_id: int | None = None
    first_name: str = Field(min_length=2, max_length=100)
    last_name: str = Field(min_length=2, max_length=100)
    phone_number: str = Field(min_length=5, max_length=30)
    document_number: str = Field(min_length=5, max_length=50)
    address: str | None = Field(default=None, max_length=255)


class ClientRead(BaseModel):
    id: int
    user_id: int | None
    first_name: str
    last_name: str
    phone_number: str
    document_number: str
    address: str | None

    model_config = {"from_attributes": True}

