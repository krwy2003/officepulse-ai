from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# podstawowe dane uzytkownika zwracane przez API (bez hasla)
class UserInfo(BaseModel):
    id: str
    username: str
    email: str = ""
    full_name: str
    role: str
    department: str
    created_at: Optional[datetime] = None


# dane wysylane w formularzu logowania (dokladna walidacja regex jest w routerze)
class LoginRequest(BaseModel):
    username: str
    password: str


# dane wysylane w formularzu rejestracji nowego konta
class RegisterRequest(BaseModel):
    username: str
    email: str = ""
    full_name: str
    role: str = "employee"
    department: str = "Engineering"
    password: str


# dane do tworzenia uzytkownika z poziomu panelu administratora
class UserCreateRequest(BaseModel):
    username: str
    email: str = ""
    full_name: str
    role: str = "employee"
    department: str = "Engineering"
    password: str


# pola ktore mozna zaktualizowac przy edycji uzytkownika
class UserUpdateRequest(BaseModel):
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    department: Optional[str] = None
    password: Optional[str] = None


# odpowiedz po udanym logowaniu lub rejestracji
class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo
