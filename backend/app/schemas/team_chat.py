from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# podstawowe dane wspolpracownika wyswietlane na liscie w komunikatorze
class ColleagueInfo(BaseModel):
    username: str
    full_name: str
    department: str
    role: str


# dane wysylane przy tworzeniu wiadomosci w czacie miedzy pracownikami
class TeamMessageCreate(BaseModel):
    channel: str = "ogólny"
    recipient_username: Optional[str] = None
    content: str


# pojedyncza wiadomosc z czatu miedzy pracownikami wraz ze statusem odczytania (Sent / Seen)
class TeamMessageInfo(BaseModel):
    id: str
    channel: str
    sender_username: str
    sender_name: str
    recipient_username: Optional[str] = None
    content: str
    is_read: bool = False
    read_at: Optional[datetime] = None
    seen_by: list[str] = Field(default_factory=list)
    created_at: datetime


# zadanie oznaczenia wiadomosci w kanale lub rozmowie 1-na-1 jako przeczytanych
class MarkReadRequest(BaseModel):
    channel: Optional[str] = None
    direct_with: Optional[str] = None


# podsumowanie nieprzeczytanych wiadomosci do powiadomien dla zalogowanego uzytkownika
class UnreadSummary(BaseModel):
    total_unread: int = 0
    direct_unread: dict[str, int] = Field(default_factory=dict)
    channel_unread: dict[str, int] = Field(default_factory=dict)
    latest_messages: list[TeamMessageInfo] = Field(default_factory=list)
