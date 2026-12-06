import re
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.schemas.auth import LoginRequest, LoginResponse, RegisterRequest, UserInfo
from app.services.auth import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Auth"])

# wyrazenia regularne (REGEX) do sprawdzania poprawnosci danych przy logowaniu i rejestracji
REGEX_LOGIN = r"^[a-zA-Z0-9_.-]{2,32}$"
REGEX_HASLO_LOGOWANIE = r"^\S{4,64}$"
REGEX_HASLO_REJESTRACJA = r"^(?=.*[a-zA-Z])(?=.*[0-9])\S{6,64}$"
REGEX_EMAIL = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
REGEX_IMIE_NAZWISKO = r"^[a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ\s-]{3,80}$"


# logowanie uzytkownika - najpierw sprawdzamy format pol regexem, a potem dane w bazie
@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest) -> LoginResponse:
    login_tekst = payload.username.strip()
    haslo_tekst = payload.password

    if not re.match(REGEX_LOGIN, login_tekst):
        raise HTTPException(
            status_code=400,
            detail="Błąd walidacji: login musi mieć 2-32 znaki (tylko litery, cyfry oraz znaki . _ -).",
        )

    if not re.match(REGEX_HASLO_LOGOWANIE, haslo_tekst):
        raise HTTPException(
            status_code=400,
            detail="Błąd walidacji: hasło musi mieć min. 4 znaki i nie może zawierać spacji.",
        )

    znaleziony = store.get_user_with_hash(login_tekst)
    if znaleziony is None:
        raise HTTPException(status_code=401, detail="Nieprawidłowy login lub hasło.")

    uzytkownik, zapisany_hash = znaleziony
    if not verify_password(haslo_tekst, zapisany_hash):
        raise HTTPException(status_code=401, detail="Nieprawidłowy login lub hasło.")

    token = create_access_token(uzytkownik)
    return LoginResponse(access_token=token, user=uzytkownik)


# rejestracja nowego konta z walidacja regex kazdego pola formularza
@router.post("/register", response_model=LoginResponse, status_code=201)
async def register(payload: RegisterRequest) -> LoginResponse:
    login_tekst = payload.username.strip()
    imie_nazwisko = payload.full_name.strip()
    email_tekst = payload.email.strip()
    dzial = payload.department.strip()
    rola = payload.role.strip()
    haslo_tekst = payload.password

    if not re.match(REGEX_LOGIN, login_tekst):
        raise HTTPException(
            status_code=400,
            detail="Login musi mieć od 2 do 32 znaków i może zawierać tylko litery, cyfry oraz znaki . _ -",
        )

    if not re.match(REGEX_IMIE_NAZWISKO, imie_nazwisko):
        raise HTTPException(
            status_code=400,
            detail="Imię i nazwisko może zawierać tylko litery, spacje i myślnik (min. 3 znaki).",
        )

    if not re.match(REGEX_EMAIL, email_tekst):
        raise HTTPException(
            status_code=400,
            detail="Podaj poprawny adres e-mail (np. jan.kowalski@firma.pl).",
        )

    if rola not in ["employee", "admin"]:
        raise HTTPException(status_code=400, detail="Wybrano nieprawidłową grupę użytkowników.")

    if not re.match(REGEX_HASLO_REJESTRACJA, haslo_tekst):
        raise HTTPException(
            status_code=400,
            detail="Hasło musi mieć min. 6 znaków (bez spacji) oraz zawierać przynajmniej jedną literę i jedną cyfrę.",
        )

    try:
        nowy_uzytkownik = store.create_user(
            username=login_tekst,
            email=email_tekst,
            full_name=imie_nazwisko,
            role=rola,
            department=dzial if dzial != "" else "Engineering",
            password_hash=hash_password(haslo_tekst),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    token = create_access_token(nowy_uzytkownik)
    return LoginResponse(access_token=token, user=nowy_uzytkownik)


# zwraca dane aktualnie zalogowanego uzytkownika na podstawie tokenu
@router.get("/me", response_model=UserInfo)
async def auth_me(current_user: UserInfo = Depends(get_current_user)) -> UserInfo:
    znaleziony = store.get_user_with_hash(current_user.username)
    if znaleziony is None:
        raise HTTPException(status_code=401, detail="Konto użytkownika już nie istnieje.")
    return znaleziony[0]
