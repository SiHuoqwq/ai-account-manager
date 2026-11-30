from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    email: EmailStr
    role: Literal["admin", "employee"]

    model_config = {"from_attributes": True}
