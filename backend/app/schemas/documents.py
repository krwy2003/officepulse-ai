from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# skrocone informacje o dokumencie wyswietlane w tabeli
class DocumentInfo(BaseModel):
    id: str
    title: str
    filename: str
    author: str
    category: str = "Ogólne"
    source_path: str
    content_type: str
    status: str
    chunk_count: int
    created_at: datetime
    updated_at: datetime


# pojedynczy kawalek (chunk) dokumentu
class DocumentChunkInfo(BaseModel):
    id: str
    chunk_index: int
    content: str


# pelne dane dokumentu razem z calym tekstem i lista jego fragmentow
class DocumentDetail(DocumentInfo):
    raw_content: str = ""
    chunks: list[DocumentChunkInfo] = []


# dane wysylane przy tworzeniu dokumentu tekstowego w edytorze
class DocumentTextCreate(BaseModel):
    title: str
    author: str = "Administrator IT"
    category: str = "Ogólne"
    filename: Optional[str] = None
    content: str


# dane wysylane przy edycji istniejacego dokumentu
class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    author: Optional[str] = None
    category: Optional[str] = None
    content: Optional[str] = None


# odpowiedz po dodaniu nowego dokumentu do bazy
class DocumentUploadResponse(BaseModel):
    document: DocumentInfo
    message: str
