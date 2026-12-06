from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class UserInfo(BaseModel):
    id: str
    username: str
    email: str = ""
    full_name: str
    role: str
    department: str
    created_at: Optional[datetime] = None


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(default="", max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="employee", pattern="^(employee|admin)$")
    department: str = Field(default="Engineering", min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(default="", max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="employee", pattern="^(employee|admin)$")
    department: str = Field(default="Engineering", min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserUpdateRequest(BaseModel):
    email: Optional[str] = Field(default=None, max_length=128)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[str] = Field(default=None, pattern="^(employee|admin)$")
    department: Optional[str] = Field(default=None, min_length=2, max_length=64)
    password: Optional[str] = Field(default=None, min_length=4, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo
