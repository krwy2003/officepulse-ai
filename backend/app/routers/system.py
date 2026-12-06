from fastapi import APIRouter

from app.config import settings
from app.dependencies import store
from app.schemas.system import HealthResponse, ServiceStatus
from app.services.llm import check_ollama_health

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    db_status, db_detail = store.check_health()
    ollama_status, ollama_detail = await check_ollama_health()
    overall = "ok" if db_status == "ok" else "degraded"
    return HealthResponse(
        status=overall,
        version=settings.app_version,
        backend=ServiceStatus(status="ok", detail="FastAPI aktywne"),
        database=ServiceStatus(status=db_status, detail=db_detail),
        ollama=ServiceStatus(status=ollama_status, detail=ollama_detail),
    )
