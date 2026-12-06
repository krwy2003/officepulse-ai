from contextlib import asynccontextmanager
import os
from pathlib import Path
import re
import time
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.schemas import (
    ChatMessageInfo,
    ChatRequest,
    ChatResponse,
    DocumentDetail,
    DocumentInfo,
    DocumentTextCreate,
    DocumentUpdate,
    DocumentUploadResponse,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    QueryLogInfo,
    RegisterRequest,
    ServiceStatus,
    TicketCreate,
    TicketInfo,
    TicketStatusUpdate,
    TicketUpdate,
    UserCreateRequest,
    UserInfo,
    UserUpdateRequest,
)
from app.services.auth import (
    create_access_token,
    decode_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)
from app.services.chunking import chunk_text, extract_text_from_file
from app.services.database import create_store
from app.services.embeddings import get_embedding
from app.services.llm import check_ollama_health, generate_answer, infer_support_team


store = create_store()


async def seed_initial_documents() -> None:
    """Ensure DB schema/users/tickets exist and index bundled seed documents if empty."""
    try:
        store.ensure_schema_and_seed()
        existing = store.list_documents()
        if existing:
            return
    except Exception:
        return

    seed_dir = Path(settings.seed_docs_dir)
    if not seed_dir.exists():
        local_seed = Path(__file__).resolve().parents[2] / "seed_docs"
        seed_dir = local_seed if local_seed.exists() else seed_dir

    if not seed_dir.exists():
        return

    for file_path in sorted(seed_dir.glob("*.md")):
        raw = file_path.read_bytes()
        text = extract_text_from_file(raw, file_path.name)
        chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
        if not chunks:
            continue
        pairs = [(c, await get_embedding(c)) for c in chunks]
        first_line = text.splitlines()[0].lstrip("# ").strip() if text else file_path.stem
        store.create_document(
            title=first_line or file_path.stem,
            filename=file_path.name,
            author="OfficePulse Seed",
            source_path=f"seed_docs/{file_path.name}",
            content_type="text/markdown",
            raw_content=text,
            chunks_with_embeddings=pairs,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    await seed_initial_documents()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Lokalny asystent AI (RAG) wspierający zespoły Tech/IT oraz onboarding — z uwierzytelnianiem RBAC i pełnym systemem CRUD.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def _process_chat(query: str, session_id: str) -> ChatResponse:
    started = time.perf_counter()
    query_vec = await get_embedding(query)
    candidates = store.search_chunks(query_vec, top_k=settings.top_k_chunks)
    relevant = [c for c in candidates if c.similarity >= settings.similarity_threshold]

    store.add_message(session_id, "user", query, [])

    if not relevant:
        suggestion = infer_support_team(query)
        answer = (
            "Nie znalazłem w bazie wiedzy dokumentacji odpowiadającej na Twoje pytanie.\n\n"
            f"Rekomendacja: skontaktuj się z **{suggestion.recommended_team}** "
            "lub wygeneruj zgłoszenie (ticket) bezpośrednio poniżej."
        )
        store.add_message(session_id, "assistant", answer, [])
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        top_sim = candidates[0].similarity if candidates else None
        store.log_query(session_id, query, 0, top_sim, True, elapsed_ms)
        return ChatResponse(
            session_id=session_id,
            answer=answer,
            sources=[],
            missing_knowledge=True,
            support_suggestion=suggestion,
            llm_mode="none",
        )

    answer, llm_mode = await generate_answer(query, relevant)
    sources_payload = [s.model_dump() for s in relevant]
    store.add_message(session_id, "assistant", answer, sources_payload)

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    store.log_query(session_id, query, len(relevant), relevant[0].similarity, llm_mode != "ollama", elapsed_ms)

    return ChatResponse(
        session_id=session_id,
        answer=answer,
        sources=relevant,
        missing_knowledge=False,
        support_suggestion=None,
        llm_mode=llm_mode,
    )


# ==================== SYSTEM ====================

@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health() -> HealthResponse:
    db_status, db_detail = store.check_health()
    ollama_status, ollama_detail = await check_ollama_health()
    overall = "ok" if db_status == "ok" else "degraded"
    return HealthResponse(
        status=overall,
        version=settings.app_version,
        backend=ServiceStatus(status="ok", detail="FastAPI aktywne"),
        database=ServiceStatus(status=db_status, detail=db_detail),
        ollama=ServiceStatus(status=ollama_status, detail=ollama_detail),
    )


# ==================== AUTHENTICATION ====================

@app.post("/auth/login", response_model=LoginResponse, tags=["Auth"])
async def login(payload: LoginRequest) -> LoginResponse:
    found = store.get_user_with_hash(payload.username.strip())
    if not found or not verify_password(payload.password, found[1]):
        raise HTTPException(status_code=401, detail="Nieprawidłowy login lub hasło.")
    user = found[0]
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=user)


@app.post("/auth/register", response_model=LoginResponse, status_code=201, tags=["Auth"])
async def register(payload: RegisterRequest) -> LoginResponse:
    username = payload.username.strip()
    if not re.match(r"^[a-zA-Z0-9_.-]+$", username):
        raise HTTPException(status_code=400, detail="Login może zawierać tylko litery, cyfry oraz znaki . _ -")
    try:
        user = store.create_user(
            username=username,
            email=payload.email.strip(),
            full_name=payload.full_name.strip(),
            role=payload.role,
            department=payload.department.strip(),
            password_hash=hash_password(payload.password),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=user)


@app.get("/auth/me", response_model=UserInfo, tags=["Auth"])
async def auth_me(current_user: UserInfo = Depends(get_current_user)) -> UserInfo:
    # Verify user still exists in DB (in case DB was reset or user deleted)
    found = store.get_user_with_hash(current_user.username)
    if not found:
        raise HTTPException(status_code=401, detail="Konto użytkownika już nie istnieje.")
    return found[0]


# ==================== USERS CRUD (Admin) ====================

@app.get("/users", response_model=list[UserInfo], tags=["Users CRUD"])
async def list_users(current_user: UserInfo = Depends(require_admin)) -> list[UserInfo]:
    return store.list_users()


@app.get("/users/{user_id}", response_model=UserInfo, tags=["Users CRUD"])
async def get_user(user_id: str, current_user: UserInfo = Depends(require_admin)) -> UserInfo:
    user = store.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    return user


@app.post("/users", response_model=UserInfo, status_code=201, tags=["Users CRUD"])
async def create_user_endpoint(
    payload: UserCreateRequest, current_user: UserInfo = Depends(require_admin)
) -> UserInfo:
    try:
        return store.create_user(
            username=payload.username.strip(),
            email=payload.email.strip(),
            full_name=payload.full_name.strip(),
            role=payload.role,
            department=payload.department.strip(),
            password_hash=hash_password(payload.password),
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.put("/users/{user_id}", response_model=UserInfo, tags=["Users CRUD"])
async def update_user_endpoint(
    user_id: str, payload: UserUpdateRequest, current_user: UserInfo = Depends(require_admin)
) -> UserInfo:
    phash = hash_password(payload.password) if payload.password else None
    updated = store.update_user(
        user_id=user_id,
        email=payload.email.strip() if payload.email is not None else None,
        full_name=payload.full_name.strip() if payload.full_name is not None else None,
        role=payload.role,
        department=payload.department.strip() if payload.department is not None else None,
        password_hash=phash,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    return updated


@app.delete("/users/{user_id}", tags=["Users CRUD"])
async def delete_user_endpoint(user_id: str, current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    target = store.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Nie znaleziono użytkownika.")
    if target.username.lower() == current_user.username.lower():
        raise HTTPException(status_code=400, detail="Nie można usunąć aktualnie zalogowanego konta.")
    store.delete_user(user_id)
    return {"message": f"Użytkownik '{target.username}' został usunięty."}


# ==================== CHAT & RAG ====================

@app.post("/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest, current_user: UserInfo = Depends(get_current_user)) -> ChatResponse:
    return await _process_chat(request.query.strip(), request.session_id.strip())


@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket) -> None:
    token = websocket.query_params.get("token", "")
    user = decode_access_token(token) if token else None
    if not user:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    try:
        while True:
            payload = await websocket.receive_json()
            query = str(payload.get("query", "")).strip()
            session_id = str(payload.get("session_id", "ws-default")).strip() or "ws-default"
            if not query:
                await websocket.send_json({"error": "Pole 'query' jest wymagane."})
                continue
            await websocket.send_json({"type": "status", "message": "Przeszukiwanie bazy wiedzy..."})
            response = await _process_chat(query, session_id)
            await websocket.send_json({"type": "result", "data": response.model_dump(mode="json")})
    except WebSocketDisconnect:
        return


@app.get("/sessions/{session_id}", response_model=list[ChatMessageInfo], tags=["Chat"])
async def get_session_history(
    session_id: str, current_user: UserInfo = Depends(get_current_user)
) -> list[ChatMessageInfo]:
    return store.get_session_messages(session_id)


# ==================== DOCUMENTS CRUD ====================

@app.post("/documents", response_model=DocumentUploadResponse, status_code=201, tags=["Documents CRUD"])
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


@app.post("/documents/text", response_model=DocumentUploadResponse, status_code=201, tags=["Documents CRUD"])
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


@app.get("/documents", response_model=list[DocumentInfo], tags=["Documents CRUD"])
async def list_documents(current_user: UserInfo = Depends(get_current_user)) -> list[DocumentInfo]:
    return store.list_documents()


@app.get("/documents/{doc_id}", response_model=DocumentDetail, tags=["Documents CRUD"])
async def get_document(doc_id: str, current_user: UserInfo = Depends(get_current_user)) -> DocumentDetail:
    doc = store.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return doc


@app.put("/documents/{doc_id}", response_model=DocumentInfo, tags=["Documents CRUD"])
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


@app.delete("/documents/{doc_id}", tags=["Documents CRUD"])
async def delete_document(doc_id: str, current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    if not store.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="Nie znaleziono dokumentu.")
    return {"message": "Dokument oraz jego wektory zostały usunięte z bazy wiedzy."}


# ==================== TICKETS CRUD ====================

@app.post("/tickets", response_model=TicketInfo, status_code=201, tags=["Tickets CRUD"])
async def create_ticket(
    ticket: TicketCreate, current_user: UserInfo = Depends(get_current_user)
) -> TicketInfo:
    return store.create_ticket(
        session_id=ticket.session_id,
        title=ticket.title.strip(),
        description=ticket.description.strip(),
        target_team=ticket.target_team.strip(),
        priority=ticket.priority,
        created_by=current_user.username,
    )


@app.get("/tickets", response_model=list[TicketInfo], tags=["Tickets CRUD"])
async def list_tickets(current_user: UserInfo = Depends(get_current_user)) -> list[TicketInfo]:
    return store.list_tickets()


@app.get("/tickets/{ticket_id}", response_model=TicketInfo, tags=["Tickets CRUD"])
async def get_ticket(ticket_id: str, current_user: UserInfo = Depends(get_current_user)) -> TicketInfo:
    ticket = store.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return ticket


@app.put("/tickets/{ticket_id}", response_model=TicketInfo, tags=["Tickets CRUD"])
async def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    current_user: UserInfo = Depends(get_current_user),
) -> TicketInfo:
    existing = store.get_ticket(ticket_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    if current_user.role != "admin":
        if existing.created_by.lower() != current_user.username.lower():
            raise HTTPException(status_code=403, detail="Możesz edytować wyłącznie własne zgłoszenia.")
        if payload.status is not None and payload.status != existing.status:
            raise HTTPException(status_code=403, detail="Zmiana statusu zgłoszenia wymaga uprawnień Administratora.")

    updated = store.update_ticket(
        ticket_id=ticket_id,
        title=payload.title.strip() if payload.title is not None else None,
        description=payload.description.strip() if payload.description is not None else None,
        target_team=payload.target_team.strip() if payload.target_team is not None else None,
        priority=payload.priority,
        status=payload.status,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return updated


@app.patch("/tickets/{ticket_id}", response_model=TicketInfo, tags=["Tickets CRUD"])
async def update_ticket_status(
    ticket_id: str,
    payload: TicketStatusUpdate,
    current_user: UserInfo = Depends(require_admin),
) -> TicketInfo:
    updated = store.update_ticket(ticket_id=ticket_id, status=payload.status)
    if not updated:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return updated


@app.delete("/tickets/{ticket_id}", tags=["Tickets CRUD"])
async def delete_ticket(ticket_id: str, current_user: UserInfo = Depends(get_current_user)) -> dict[str, str]:
    existing = store.get_ticket(ticket_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    if current_user.role != "admin" and existing.created_by.lower() != current_user.username.lower():
        raise HTTPException(status_code=403, detail="Możesz usunąć wyłącznie własne zgłoszenie.")
    store.delete_ticket(ticket_id)
    return {"message": "Zgłoszenie zostało usunięte."}


# ==================== AUDIT LOGS CRUD (Admin) ====================

@app.get("/logs", response_model=list[QueryLogInfo], tags=["Audit CRUD"])
async def list_query_logs(current_user: UserInfo = Depends(require_admin)) -> list[QueryLogInfo]:
    return store.list_query_logs()


@app.delete("/logs/{log_id}", tags=["Audit CRUD"])
async def delete_query_log(log_id: str, current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    if not store.delete_query_log(log_id):
        raise HTTPException(status_code=404, detail="Nie znaleziono wpisu w logach.")
    return {"message": "Wpis logu został usunięty."}


@app.delete("/logs", tags=["Audit CRUD"])
async def clear_query_logs(current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    cnt = store.clear_query_logs()
    return {"message": f"Wyczyszczono logi zapytań ({cnt} wpisów)."}
