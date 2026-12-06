import os
import re
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.config import settings
from app.dependencies import store
from app.schemas.auth import UserInfo
from app.schemas.documents import (
    DocumentDetail,
    DocumentInfo,
    DocumentTextCreate,
    DocumentUpdate,
    DocumentUploadResponse,
)
from app.services.auth import get_current_user, require_admin
from app.services.chunking import chunk_text, extract_text_from_file
from app.services.embeddings import get_embedding

router = APIRouter(prefix="/documents", tags=["Documents CRUD"])


@router.post("", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    author: str = Form(default="Administrator IT"),
    current_user: UserInfo = Depends(require_admin),
) -> DocumentUploadResponse:
    filename = file.filename or "document.md"
    lower = filename.lower()
    if not (lower.endswith(".md") or lower.endswith(".txt") or lower.endswith(".pdf")):
        raise HTTPException(
            status_code=400,
            detail="Obsługiwane formaty dokumentów to wyłącznie Markdown (.md), tekst (.txt) oraz PDF (.pdf).",
        )

    raw_bytes = await file.read()
    text = extract_text_from_file(raw_bytes, filename)
    if not text:
        raise HTTPException(status_code=400, detail="Przesłany plik jest pusty lub nie udało się wyodrębnić tekstu.")

    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise HTTPException(status_code=400, detail="Nie udało się podzielić dokumentu na fragmenty.")

    pairs = [(chunk, await get_embedding(chunk)) for chunk in chunks]
    resolved_title = (title or "").strip() or os.path.splitext(filename)[0]
    doc = store.create_document(
        title=resolved_title,
        filename=filename,
        author=author.strip() or current_user.full_name,
        source_path=f"uploads/{filename}",
        content_type=file.content_type or "text/plain",
        raw_content=text,
        chunks_with_embeddings=pairs,
    )
    return DocumentUploadResponse(
        document=doc,
        message=f"Dokument '{doc.title}' został zindeksowany ({doc.chunk_count} fragmentów).",
    )


@router.post("/text", response_model=DocumentUploadResponse, status_code=201)
async def create_document_from_text(
    payload: DocumentTextCreate,
    current_user: UserInfo = Depends(require_admin),
) -> DocumentUploadResponse:
    text = payload.content.strip()
    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise HTTPException(status_code=400, detail="Treść dokumentu jest zbyt krótka.")

    pairs = [(chunk, await get_embedding(chunk)) for chunk in chunks]
    slug = re.sub(r"[^a-z0-9]+", "-", payload.title.lower()).strip("-") or "dokument"
    fname = (payload.filename or f"{slug}.md").strip()
    if not fname.endswith((".md", ".txt")):
        fname = f"{fname}.md"

    doc = store.create_document(
        title=payload.title.strip(),
        filename=fname,
        author=payload.author.strip() or current_user.full_name,
        source_path=f"editor/{fname}",
        content_type="text/markdown",
        raw_content=text,
        chunks_with_embeddings=pairs,
    )
    return DocumentUploadResponse(
        document=doc,
        message=f"Utworzono i zindeksowano dokument '{doc.title}' ({doc.chunk_count} fragmentów).",
    )


@router.get("", response_model=list[DocumentInfo])
async def list_documents(current_user: UserInfo = Depends(get_current_user)) -> list[DocumentInfo]:
    return store.list_documents()


@router.get("/{doc_id}", response_model=DocumentDetail)
async def get_document(doc_id: str, current_user: UserInfo = Depends(get_current_user)) -> DocumentDetail:
    doc = store.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return doc


@router.put("/{doc_id}", response_model=DocumentInfo)
async def update_document(
    doc_id: str,
    payload: DocumentUpdate,
    current_user: UserInfo = Depends(require_admin),
) -> DocumentInfo:
    pairs: Optional[list[tuple[str, list[float]]]] = None
    cleaned_content: Optional[str] = None
    if payload.content is not None:
        cleaned_content = payload.content.strip()
        chunks = chunk_text(cleaned_content, settings.chunk_size, settings.chunk_overlap)
        if not chunks:
            raise HTTPException(status_code=400, detail="Treść dokumentu nie może być pusta.")
        pairs = [(chunk, await get_embedding(chunk)) for chunk in chunks]

    updated = store.update_document(
        doc_id=doc_id,
        title=payload.title.strip() if payload.title is not None else None,
        author=payload.author.strip() if payload.author is not None else None,
        raw_content=cleaned_content,
        chunks_with_embeddings=pairs,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return updated


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    if not store.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return {"message": "Dokument oraz jego wektory zostały usunięte z bazy wiedzy."}
