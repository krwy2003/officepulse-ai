from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# dane potrzebne do utworzenia zgloszenia (ticketu)
class TicketCreate(BaseModel):
    session_id: Optional[str] = None
    title: str
    description: str
    target_team: str = "IT Helpdesk"
    priority: str = "medium"


# dane do edycji zgloszenia
class TicketUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    target_team: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None


# szybka zmiana samego statusu zgloszenia przez administratora
class TicketStatusUpdate(BaseModel):
    status: str


# pelny obiekt zgloszenia zwracany z bazy (z licznikiem komentarzy)
class TicketInfo(BaseModel):
    id: str
    session_id: Optional[str] = None
    title: str
    description: str
    target_team: str
    priority: str = "medium"
    status: str
    created_by: str = "pracownik"
    comment_count: int = 0
    created_at: datetime


# dane do dodania komentarza pod zgloszeniem
class TicketCommentCreate(BaseModel):
    content: str


# pojedynczy komentarz w watku zgloszenia
class TicketCommentInfo(BaseModel):
    id: str
    ticket_id: str
    author_username: str
    author_name: str
    author_role: str
    content: str
    created_at: datetime
