from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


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
