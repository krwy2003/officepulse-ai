import re
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.routers.auth import (
    REGEX_HASLO_REJESTRACJA,
    REGEX_LOGIN,
    sprawdz_poprawnosc_emaila,
    sprawdz_poprawnosc_imienia,
)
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
    email_tekst = payload.email.strip().lower()
    dzial = payload.department.strip()
    rola = payload.role.strip()

    if not re.match(REGEX_LOGIN, login_tekst):
        raise HTTPException(status_code=400, detail="Nieprawidłowy format loginu.")

    blad_imienia = sprawdz_poprawnosc_imienia(imie_nazwisko)
    if blad_imienia != "":
        raise HTTPException(status_code=400, detail=blad_imienia)

    blad_emaila = sprawdz_poprawnosc_emaila(email_tekst)
    if blad_emaila != "":
        raise HTTPException(status_code=400, detail=blad_emaila)

    if rola not in ["employee", "hr", "admin"]:
        raise HTTPException(status_code=400, detail="Wybrano nieprawidłową rolę użytkownika.")

    if dzial == "" or len(dzial) > 64:
        raise HTTPException(status_code=400, detail="Podaj poprawną nazwę działu (1-64 znaki).")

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
            role=rola,
            department=dzial,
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

    nowy_email = None
    if payload.email is not None:
        nowy_email = payload.email.strip().lower()
        blad_emaila = sprawdz_poprawnosc_emaila(nowy_email)
        if blad_emaila != "":
            raise HTTPException(status_code=400, detail=blad_emaila)

    nowe_imie = None
    if payload.full_name is not None:
        nowe_imie = payload.full_name.strip()
        blad_imienia = sprawdz_poprawnosc_imienia(nowe_imie)
        if blad_imienia != "":
            raise HTTPException(status_code=400, detail=blad_imienia)

    nowa_rola = None
    if payload.role is not None:
        nowa_rola = payload.role.strip()
        if nowa_rola not in ["employee", "hr", "admin"]:
            raise HTTPException(status_code=400, detail="Wybrano nieprawidłową rolę użytkownika.")

    nowy_dzial = None
    if payload.department is not None:
        nowy_dzial = payload.department.strip()
        if nowy_dzial == "" or len(nowy_dzial) > 64:
            raise HTTPException(status_code=400, detail="Podaj poprawną nazwę działu (1-64 znaki).")

    try:
        zaktualizowany = store.update_user(
            user_id=user_id,
            email=nowy_email,
            full_name=nowe_imie,
            role=nowa_rola,
            department=nowy_dzial,
            password_hash=nowy_hash,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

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
