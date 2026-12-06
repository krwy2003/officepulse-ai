import re
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, UserInfo
from app.services.auth import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest) -> LoginResponse:
    found = store.get_user_with_hash(payload.username.strip())
    if not found or not verify_password(payload.password, found[1]):
        raise HTTPException(status_code=401, detail="Nieprawidłowy login lub hasło.")
    user = found[0]
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=user)


@router.post("/register", response_model=LoginResponse, status_code=201)
async def register(payload: RegisterRequest) -> LoginResponse:
    username = payload.username.strip()
    if not re.match(r"^[a-zA-Z0-9_.-]+$", username):
        raise HTTPException(status_code=400, detail="Login może zawierać tylko litery, cyfry oraz znaki . _ -")
    try:
        user = store.create_user(
            username=username,
            email=payload.email.strip(),
            full_name=payload.full_name.strip(),
            role=payload.role,
            department=payload.department.strip(),
            password_hash=hash_password(payload.password),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=user)


@router.get("/me", response_model=UserInfo)
async def auth_me(current_user: UserInfo = Depends(get_current_user)) -> UserInfo:
    found = store.get_user_with_hash(current_user.username)
    if not found:
        raise HTTPException(status_code=401, detail="Konto użytkownika już nie istnieje.")
    return found[0]
