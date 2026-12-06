from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000, description="User question")
    session_id: str = Field(..., min_length=1, max_length=128, description="Conversation session ID")


class SourceChunk(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    source_path: str
    author: str
    similarity: float
    content: str


class SupportSuggestion(BaseModel):
    recommended_team: str
    reason: str
    can_create_ticket: bool = True


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list[SourceChunk] = []
    missing_knowledge: bool = False
    support_suggestion: Optional[SupportSuggestion] = None
    llm_mode: str = "ollama"


class ChatMessageInfo(BaseModel):
    id: str
    role: str
    content: str
    sources: list[dict[str, Any]] = []
    created_at: datetime
