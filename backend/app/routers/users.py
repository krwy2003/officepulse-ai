from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.schemas.auth import UserCreateRequest, UserInfo, UserUpdateRequest
from app.services.auth import hash_password, require_admin

router = APIRouter(prefix="/users", tags=["Users CRUD"])


@router.get("", response_model=list[UserInfo])
async def list_users(current_user: UserInfo = Depends(require_admin)) -> list[UserInfo]:
    return store.list_users()


@router.get("/{user_id}", response_model=UserInfo)
async def get_user(user_id: str, current_user: UserInfo = Depends(require_admin)) -> UserInfo:
    user = store.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    return user


@router.post("", response_model=UserInfo, status_code=201)
async def create_user_endpoint(
    payload: UserCreateRequest, current_user: UserInfo = Depends(require_admin)
) -> UserInfo:
    try:
        return store.create_user(
            username=payload.username.strip(),
            email=payload.email.strip(),
            full_name=payload.full_name.strip(),
            role=payload.role,
            department=payload.department.strip(),
            password_hash=hash_password(payload.password),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/{user_id}", response_model=UserInfo)
async def update_user_endpoint(
    user_id: str, payload: UserUpdateRequest, current_user: UserInfo = Depends(require_admin)
) -> UserInfo:
    phash = hash_password(payload.password) if payload.password else None
    updated = store.update_user(
        user_id=user_id,
        email=payload.email.strip() if payload.email is not None else None,
        full_name=payload.full_name.strip() if payload.full_name is not None else None,
        role=payload.role,
        department=payload.department.strip() if payload.department is not None else None,
        password_hash=phash,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    return updated


@router.delete("/{user_id}")
async def delete_user_endpoint(user_id: str, current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    target = store.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    if target.username.lower() == current_user.username.lower():
        raise HTTPException(status_code=400, detail="Nie można usunąć aktualnie zalogowanego konta.")
    store.delete_user(user_id)
    return {"message": f"Użytkownik '{target.username}' został usunięty."}
