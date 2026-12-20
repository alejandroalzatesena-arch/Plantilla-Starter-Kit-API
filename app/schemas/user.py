from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Role = Literal["admin", "user"]


class UserBase(BaseModel):
    email: EmailStr = Field(..., examples=["usuario@example.com"])
    full_name: str | None = Field(default=None, max_length=120, examples=["Ada Lovelace"])


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=128, examples=["MiPasswordSegura123!"])


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., examples=[1])
    role: Role = Field(..., examples=["user"])
    is_active: bool = Field(..., examples=[True])
    created_at: datetime
    updated_at: datetime
