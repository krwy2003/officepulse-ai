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


# pelny obiekt zgloszenia zwracany z bazy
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
