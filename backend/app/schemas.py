from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


# --- Auth & Users CRUD ---

class UserInfo(BaseModel):
    id: str
    username: str
    email: str = ""
    full_name: str
    role: str
    department: str
    created_at: Optional[datetime] = None


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(default="", max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="employee", pattern="^(employee|admin)$")
    department: str = Field(default="Engineering", min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(default="", max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="employee", pattern="^(employee|admin)$")
    department: str = Field(default="Engineering", min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class UserUpdateRequest(BaseModel):
    email: Optional[str] = Field(default=None, max_length=128)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    role: Optional[str] = Field(default=None, pattern="^(employee|admin)$")
    department: Optional[str] = Field(default=None, min_length=2, max_length=64)
    password: Optional[str] = Field(default=None, min_length=4, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo


# --- Chat & RAG ---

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


# --- Documents CRUD ---

class DocumentInfo(BaseModel):
    id: str
    title: str
    filename: str
    author: str
    source_path: str
    content_type: str
    status: str
    chunk_count: int
    created_at: datetime
    updated_at: datetime


class DocumentChunkInfo(BaseModel):
    id: str
    chunk_index: int
    content: str


class DocumentDetail(DocumentInfo):
    raw_content: str = ""
    chunks: list[DocumentChunkInfo] = []


class DocumentTextCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    author: str = Field(default="Administrator IT", min_length=2, max_length=120)
    filename: Optional[str] = Field(default=None, max_length=255)
    content: str = Field(..., min_length=5, max_length=200000)


class DocumentUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=255)
    author: Optional[str] = Field(default=None, min_length=2, max_length=120)
    content: Optional[str] = Field(default=None, min_length=5, max_length=200000)


class DocumentUploadResponse(BaseModel):
    document: DocumentInfo
    message: str


# --- Tickets CRUD ---

class TicketCreate(BaseModel):
    session_id: Optional[str] = None
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5, max_length=4000)
    target_team: str = Field(default="IT Helpdesk", max_length=64)
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")


class TicketUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, min_length=5, max_length=4000)
    target_team: Optional[str] = Field(default=None, max_length=64)
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    status: Optional[str] = Field(default=None, pattern="^(open|in_progress|resolved)$")


class TicketStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(open|in_progress|resolved)$")


class TicketInfo(BaseModel):
    id: str
    session_id: Optional[str] = None
    title: str
    description: str
    target_team: str
    priority: str = "medium"
    status: str
    created_by: str = "pracownik"
    created_at: datetime


# --- Health & Audit Logs ---

class ServiceStatus(BaseModel):
    status: str
    detail: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    backend: ServiceStatus
    database: ServiceStatus
    ollama: ServiceStatus


class QueryLogInfo(BaseModel):
    id: str
    session_id: str
    query: str
    matched_chunks: int
    top_similarity: Optional[float] = None
    used_fallback: bool
    latency_ms: int
    created_at: datetime
