from fastapi import APIRouter

from app.config import settings
from app.dependencies import store
from app.schemas.system import HealthResponse, ServiceStatus
from app.services.llm import check_ollama_health

router = APIRouter(tags=["System"])


# endpoint sprawdzajacy czy backend, baza danych i serwer Ollama dzialaja poprawnie
@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    db_status, db_opis = store.check_health()
    ollama_status, ollama_opis = await check_ollama_health()
    ogolny_stan = "ok" if db_status == "ok" else "degraded"

    return HealthResponse(
        status=ogolny_stan,
        version=settings.app_version,
        backend=ServiceStatus(status="ok", detail="FastAPI działa"),
        database=ServiceStatus(status=db_status, detail=db_opis),
        ollama=ServiceStatus(status=ollama_status, detail=ollama_opis),
    )
