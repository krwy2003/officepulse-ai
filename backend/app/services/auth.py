import base64
import hashlib
import hmac
import json
import time
from typing import Optional

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.schemas.auth import UserInfo

# prosty schemat autoryzacji przez naglowek Authorization: Bearer <token>
bearer_scheme = HTTPBearer(auto_error=False)


# funkcja zamienia haslo na skrot SHA-256 zebysmy nie trzymali czystego tekstu w bazie
def hash_password(password: str) -> str:
    tekst_bajty = password.encode("utf-8")
    return hashlib.sha256(tekst_bajty).hexdigest()


# porownujemy podane haslo z zahashowanym haslem z bazy
def verify_password(password: str, password_hash: str) -> bool:
    obliczony_hash = hash_password(password)
    return obliczony_hash == password_hash


# tworzymy prosty token sesji podpisany kluczem z konfiguracji
def create_access_token(user: UserInfo) -> str:
    dane = {
        "uid": user.id,
        "sub": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "department": user.department,
        "exp": int(time.time()) + settings.token_ttl_seconds,
    }

    # zamieniamy slownik na tekst json i kodujemy w base64
    dane_json = json.dumps(dane).encode("utf-8")
    zakodowane = base64.urlsafe_b64encode(dane_json).decode("ascii").rstrip("=")

    # generujemy podpis hmac zeby nikt nie mogl recznie podmienic roli w tokenie
    klucz = settings.auth_secret.encode("utf-8")
    podpis = hmac.new(klucz, zakodowane.encode("ascii"), hashlib.sha256).hexdigest()

    return zakodowane + "." + podpis


# odczytujemy dane uzytkownika z tokenu i sprawdzamy czy token jest wazny
def decode_access_token(token: str) -> Optional[UserInfo]:
    if "." not in token:
        return None

    czesci = token.split(".", 1)
    zakodowane = czesci[0]
    otrzymany_podpis = czesci[1]

    klucz = settings.auth_secret.encode("utf-8")
    oczekiwany_podpis = hmac.new(klucz, zakodowane.encode("ascii"), hashlib.sha256).hexdigest()

    if otrzymany_podpis != oczekiwany_podpis:
        return None

    try:
        # uzupelniamy znaki '=' wymagane przez dekoder base64
        brakujace = (4 - len(zakodowane) % 4) % 4
        uzupelnione = zakodowane + ("=" * brakujace)
        zdekodowane_bajty = base64.urlsafe_b64decode(uzupelnione)
        dane = json.loads(zdekodowane_bajty.decode("utf-8"))

        # sprawdzamy czy token nie wygasl
        if dane.get("exp", 0) < time.time():
            return None

        return UserInfo(
            id=dane.get("uid", dane["sub"]),
            username=dane["sub"],
            email=dane.get("email", ""),
            full_name=dane["full_name"],
            role=dane["role"],
            department=dane["department"],
        )
    except Exception:
        return None


# zaleznosc FastAPI sprawdzajaca czy uzytkownik jest zalogowany
def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> UserInfo:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Musisz się zalogować, aby wykonać tę akcję.")

    user = decode_access_token(credentials.credentials)
    if user is None:
        raise HTTPException(status_code=401, detail="Sesja wygasła lub token jest nieprawidłowy.")

    return user


# blokada dla akcji przeznaczonych wylacznie dla administratora systemu (np. zarzadzanie uzytkownikami)
def require_admin(user: UserInfo = Depends(get_current_user)) -> UserInfo:
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Brak uprawnień. Zarządzanie użytkownikami jest dostępne tylko dla Administratora.",
        )
    return user


# blokada dla zarzadzania baza wiedzy i logami (dostepna dla Administratora oraz HR / Content Managera)
def require_content_manager(user: UserInfo = Depends(get_current_user)) -> UserInfo:
    if user.role not in ["admin", "hr"]:
        raise HTTPException(
            status_code=403,
            detail="Brak uprawnień. Ta opcja wymaga roli Administratora lub HR.",
        )
    return user
