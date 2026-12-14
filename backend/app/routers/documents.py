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
from app.services.auth import get_current_user, require_content_manager
from app.services.chunking import chunk_text, extract_text_from_file
from app.services.embeddings import get_embedding

router = APIRouter(prefix="/documents", tags=["Documents CRUD"])


# pomocnicza funkcja budujaca liste fragmentow razem z wektorami uwzgledniajacymi tytul, kategorie i nazwe pliku
async def _przygotuj_fragmenty_z_wektorami(
    tytul: str, nazwa_pliku: str, autor: str, kategoria: str, fragmenty: list[str]
) -> list[tuple[str, list[float]]]:
    pary_fragment_wektor = []
    for frag in fragmenty:
        # doklejamy tytul, kategorie, plik i autora do tekstu dla wektora, zeby czat kojarzyl dokument z dzialem
        tekst_do_wektora = (
            f"Tytuł dokumentu: {tytul}\n"
            f"Kategoria: {kategoria}\n"
            f"Nazwa pliku: {nazwa_pliku}\n"
            f"Autor: {autor}\n\n"
            f"{frag}"
        )
        wektor = await get_embedding(tekst_do_wektora)
        pary_fragment_wektor.append((frag, wektor))
    return pary_fragment_wektor


# wgrywanie nowego dokumentu z pliku (.md, .txt, .pdf) i zapisanie jego wektorow w bazie
@router.post("", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    author: str = Form(default="Administrator IT"),
    category: str = Form(default="Ogólne"),
    current_user: UserInfo = Depends(require_content_manager),
) -> DocumentUploadResponse:
    nazwa_pliku = file.filename or "document.md"
    mala_nazwa = nazwa_pliku.lower()

    if not (mala_nazwa.endswith(".md") or mala_nazwa.endswith(".txt") or mala_nazwa.endswith(".pdf")):
        raise HTTPException(
            status_code=400,
            detail="Obsługiwane formaty dokumentów to tylko .md, .txt oraz .pdf.",
        )

    surowe_bajty = await file.read()
    tekst = extract_text_from_file(surowe_bajty, nazwa_pliku)
    if tekst == "":
        raise HTTPException(status_code=400, detail="Przesłany plik jest pusty.")

    fragmenty = chunk_text(tekst, settings.chunk_size, settings.chunk_overlap)
    if len(fragmenty) == 0:
        raise HTTPException(status_code=400, detail="Nie udało się podzielić dokumentu na fragmenty.")

    # najpierw ustalamy koncowy tytul i autora, zeby uwzglednic je przy liczeniu wektorow
    tytul_koncowy = (title or "").strip()
    if tytul_koncowy == "":
        tytul_koncowy = os.path.splitext(nazwa_pliku)[0]

    autor_koncowy = author.strip() if author.strip() != "" else current_user.full_name
    kategoria_koncowa = category.strip() if category.strip() != "" else "Ogólne"

    pary_fragment_wektor = await _przygotuj_fragmenty_z_wektorami(
        tytul=tytul_koncowy,
        nazwa_pliku=nazwa_pliku,
        autor=autor_koncowy,
        kategoria=kategoria_koncowa,
        fragmenty=fragmenty,
    )

    dok = store.create_document(
        title=tytul_koncowy,
        filename=nazwa_pliku,
        author=autor_koncowy,
        source_path=f"uploads/{nazwa_pliku}",
        content_type=file.content_type or "text/plain",
        raw_content=tekst,
        chunks_with_embeddings=pary_fragment_wektor,
        category=kategoria_koncowa,
    )
    return DocumentUploadResponse(
        document=dok,
        message=f"Dokument '{dok.title}' został zindeksowany ({dok.chunk_count} fragmentów).",
    )


# dodawanie dokumentu wpisanego bezposrednio w formularzu tekstowym w aplikacji
@router.post("/text", response_model=DocumentUploadResponse, status_code=201)
async def create_document_from_text(
    payload: DocumentTextCreate,
    current_user: UserInfo = Depends(require_content_manager),
) -> DocumentUploadResponse:
    tekst = payload.content.strip()
    tytul = payload.title.strip()
    if tytul == "" or tekst == "":
        raise HTTPException(status_code=400, detail="Podaj tytuł oraz treść dokumentu.")

    fragmenty = chunk_text(tekst, settings.chunk_size, settings.chunk_overlap)
    if len(fragmenty) == 0:
        raise HTTPException(status_code=400, detail="Treść dokumentu nie może być pusta.")

    prosta_nazwa = re.sub(r"[^a-z0-9]+", "-", tytul.lower()).strip("-")
    if prosta_nazwa == "":
        prosta_nazwa = "dokument"

    nazwa_pliku = (payload.filename or f"{prosta_nazwa}.md").strip()
    if not (nazwa_pliku.endswith(".md") or nazwa_pliku.endswith(".txt")):
        nazwa_pliku = nazwa_pliku + ".md"

    autor = payload.author.strip() if payload.author.strip() != "" else current_user.full_name
    kategoria = payload.category.strip() if payload.category.strip() != "" else "Ogólne"

    pary_fragment_wektor = await _przygotuj_fragmenty_z_wektorami(
        tytul=tytul,
        nazwa_pliku=nazwa_pliku,
        autor=autor,
        kategoria=kategoria,
        fragmenty=fragmenty,
    )

    dok = store.create_document(
        title=tytul,
        filename=nazwa_pliku,
        author=autor,
        source_path=f"editor/{nazwa_pliku}",
        content_type="text/markdown",
        raw_content=tekst,
        chunks_with_embeddings=pary_fragment_wektor,
        category=kategoria,
    )
    return DocumentUploadResponse(
        document=dok,
        message=f"Utworzono i zindeksowano dokument '{dok.title}' ({dok.chunk_count} fragmentów).",
    )


# pobranie listy wszystkich dokumentow (z opcjonalnym filtrem kategorii)
@router.get("", response_model=list[DocumentInfo])
async def list_documents(
    category: Optional[str] = None,
    current_user: UserInfo = Depends(get_current_user),
) -> list[DocumentInfo]:
    return store.list_documents(category=category)


# pobranie szczegolow jednego dokumentu razem z trescia i chunkami
@router.get("/{doc_id}", response_model=DocumentDetail)
async def get_document(doc_id: str, current_user: UserInfo = Depends(get_current_user)) -> DocumentDetail:
    dok = store.get_document(doc_id)
    if dok is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return dok


# aktualizacja dokumentu i ponowne przeliczenie wszystkich jego fragmentow oraz wektorow
@router.put("/{doc_id}", response_model=DocumentInfo)
async def update_document(
    doc_id: str,
    payload: DocumentUpdate,
    current_user: UserInfo = Depends(require_content_manager),
) -> DocumentInfo:
    # pobieramy obecny dokument z bazy, zeby miec komplet aktualnych danych
    istniejacy = store.get_document(doc_id)
    if istniejacy is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")

    nowy_tytul = istniejacy.title
    if payload.title is not None and payload.title.strip() != "":
        nowy_tytul = payload.title.strip()

    nowy_autor = istniejacy.author
    if payload.author is not None and payload.author.strip() != "":
        nowy_autor = payload.author.strip()

    nowa_kategoria = istniejacy.category
    if payload.category is not None and payload.category.strip() != "":
        nowa_kategoria = payload.category.strip()

    nowa_tresc = istniejacy.raw_content
    if payload.content is not None:
        nowa_tresc = payload.content.strip()

    fragmenty = chunk_text(nowa_tresc, settings.chunk_size, settings.chunk_overlap)
    if len(fragmenty) == 0:
        raise HTTPException(status_code=400, detail="Treść dokumentu nie może być pusta.")

    # przeliczamy wektory na nowo z uwzglednieniem zaktualizowanego tytulu, kategorii, autora i tresci
    pary_fragment_wektor = await _przygotuj_fragmenty_z_wektorami(
        tytul=nowy_tytul,
        nazwa_pliku=istniejacy.filename,
        autor=nowy_autor,
        kategoria=nowa_kategoria,
        fragmenty=fragmenty,
    )

    zaktualizowany = store.update_document(
        doc_id=doc_id,
        title=nowy_tytul,
        author=nowy_autor,
        raw_content=nowa_tresc,
        chunks_with_embeddings=pary_fragment_wektor,
        category=nowa_kategoria,
    )
    if zaktualizowany is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return zaktualizowany


# usuwanie dokumentu z bazy
@router.delete("/{doc_id}")
async def delete_document(doc_id: str, current_user: UserInfo = Depends(require_content_manager)) -> dict[str, str]:
    czy_usunieto = store.delete_document(doc_id)
    if not czy_usunieto:
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return {"message": "Dokument został usunięty z bazy wiedzy."}
