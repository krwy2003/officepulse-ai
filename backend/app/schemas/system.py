from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# status pojedynczej uslugi (backend, baza, ollama)
class ServiceStatus(BaseModel):
    status: str
    detail: Optional[str] = None


# ogolny stan dzialania calego systemu
class HealthResponse(BaseModel):
    status: str
    version: str
    backend: ServiceStatus
    database: ServiceStatus
    ollama: ServiceStatus


# pojedynczy wpis w logach zapytan czatu
class QueryLogInfo(BaseModel):
    id: str
    session_id: str
    query: str
    matched_chunks: int
    top_similarity: Optional[float] = None
    used_fallback: bool
    latency_ms: int
    created_at: datetime
