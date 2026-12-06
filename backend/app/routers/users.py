import re
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.routers.auth import REGEX_EMAIL, REGEX_HASLO_REJESTRACJA, REGEX_IMIE_NAZWISKO, REGEX_LOGIN
from app.schemas.auth import UserCreateRequest, UserInfo, UserUpdateRequest
from app.services.auth import hash_password, require_admin

router = APIRouter(prefix="/users", tags=["Users CRUD"])


# pobranie listy wszystkich uzytkownikow w systemie (tylko dla admina)
@router.get("", response_model=list[UserInfo])
async def list_users(current_user: UserInfo = Depends(require_admin)) -> list[UserInfo]:
    return store.list_users()


# pobranie danych pojedynczego uzytkownika po jego ID
@router.get("/{user_id}", response_model=UserInfo)
async def get_user(user_id: str, current_user: UserInfo = Depends(require_admin)) -> UserInfo:
    user = store.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    return user


# utworzenie nowego konta uzytkownika przez administratora
@router.post("", response_model=UserInfo, status_code=201)
async def create_user_endpoint(
    payload: UserCreateRequest, current_user: UserInfo = Depends(require_admin)
) -> UserInfo:
    login_tekst = payload.username.strip()
    imie_nazwisko = payload.full_name.strip()
    email_tekst = payload.email.strip()

    if not re.match(REGEX_LOGIN, login_tekst):
        raise HTTPException(status_code=400, detail="Nieprawidłowy format loginu.")
    if not re.match(REGEX_IMIE_NAZWISKO, imie_nazwisko):
        raise HTTPException(status_code=400, detail="Imię i nazwisko może zawierać tylko litery i spacje.")
    if email_tekst != "" and not re.match(REGEX_EMAIL, email_tekst):
        raise HTTPException(status_code=400, detail="Nieprawidłowy format adresu e-mail.")
    if not re.match(REGEX_HASLO_REJESTRACJA, payload.password):
        raise HTTPException(
            status_code=400,
            detail="Hasło musi mieć min. 6 znaków i zawierać literę oraz cyfrę.",
        )

    try:
        return store.create_user(
            username=login_tekst,
            email=email_tekst,
            full_name=imie_nazwisko,
            role=payload.role,
            department=payload.department.strip(),
            password_hash=hash_password(payload.password),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


# edycja istniejacego konta uzytkownika
@router.put("/{user_id}", response_model=UserInfo)
async def update_user_endpoint(
    user_id: str, payload: UserUpdateRequest, current_user: UserInfo = Depends(require_admin)
) -> UserInfo:
    nowy_hash = None
    if payload.password is not None and payload.password != "":
        if not re.match(REGEX_HASLO_REJESTRACJA, payload.password):
            raise HTTPException(
                status_code=400,
                detail="Nowe hasło musi mieć min. 6 znaków i zawierać literę oraz cyfrę.",
            )
        nowy_hash = hash_password(payload.password)

    nowy_email = payload.email.strip() if payload.email is not None else None
    if nowy_email is not None and nowy_email != "" and not re.match(REGEX_EMAIL, nowy_email):
        raise HTTPException(status_code=400, detail="Nieprawidłowy format adresu e-mail.")

    nowe_imie = payload.full_name.strip() if payload.full_name is not None else None
    nowy_dzial = payload.department.strip() if payload.department is not None else None

    zaktualizowany = store.update_user(
        user_id=user_id,
        email=nowy_email,
        full_name=nowe_imie,
        role=payload.role,
        department=nowy_dzial,
        password_hash=nowy_hash,
    )
    if zaktualizowany is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    return zaktualizowany


# usuwanie konta uzytkownika (nie pozwalamy usunac samego siebie)
@router.delete("/{user_id}")
async def delete_user_endpoint(user_id: str, current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    cel = store.get_user_by_id(user_id)
    if cel is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    if cel.username.lower() == current_user.username.lower():
        raise HTTPException(status_code=400, detail="Nie można usunąć aktualnie zalogowanego konta.")

    store.delete_user(user_id)
    return {"message": f"Użytkownik '{cel.username}' został usunięty."}
