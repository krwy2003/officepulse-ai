from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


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
