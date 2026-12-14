from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


# zapytanie wysylane przez uzytkownika na czacie (z opcjonalnym filtrem kategorii dokumentow)
class ChatRequest(BaseModel):
    query: str
    session_id: str
    category: Optional[str] = None


# pojedynczy znaleziony fragment dokumentacji z bazy wektorowej
class SourceChunk(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    source_path: str
    author: str
    category: str = "Ogólne"
    similarity: float
    content: str


# podpowiedz do jakiego dzialu zglosic problem gdy w bazie nie ma wiedzy
class SupportSuggestion(BaseModel):
    recommended_team: str
    reason: str
    can_create_ticket: bool = True


# pelna odpowiedz czatu razem ze zrodlami
class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list[SourceChunk] = []
    missing_knowledge: bool = False
    support_suggestion: Optional[SupportSuggestion] = None
    llm_mode: str = "ollama"


# pojedyncza wiadomosc zapisana w historii sesji
class ChatMessageInfo(BaseModel):
    id: str
    role: str
    content: str
    sources: list[dict[str, Any]] = []
    created_at: datetime
