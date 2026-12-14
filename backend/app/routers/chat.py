from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect

from app.dependencies import store
from app.schemas.auth import UserInfo
from app.schemas.chat import ChatMessageInfo, ChatRequest, ChatResponse
from app.services.auth import decode_access_token, get_current_user
from app.services.rag import build_random_suggestions, process_chat

router = APIRouter(tags=["Chat"])


# zwraca losowe propozycje pytan wygenerowane z dokumentow (opcjonalnie z wybranej kategorii) i zgloszen
@router.get("/chat/suggestions", response_model=list[str])
async def get_chat_suggestions(
    limit: int = 4,
    category: Optional[str] = None,
    current_user: UserInfo = Depends(get_current_user),
) -> list[str]:
    if limit < 1:
        limit = 1
    if limit > 10:
        limit = 10
    return build_random_suggestions(limit, category=category)


# glowny endpoint czatu przyjmujacy pytanie uzytkownika (z opcjonalnym filtrem kategorii) i zwracajacy odpowiedz modelu
@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, current_user: UserInfo = Depends(get_current_user)) -> ChatResponse:
    pytanie = request.query.strip()
    sesja = request.session_id.strip()
    kategoria = request.category.strip() if request.category is not None else None
    if kategoria == "" or (kategoria is not None and kategoria.lower() == "all"):
        kategoria = None
    if pytanie == "":
        raise HTTPException(status_code=400, detail="Treść pytania nie może być pusta.")
    return await process_chat(pytanie, sesja, category=kategoria)


# polaczenie WebSocket do asynchronicznej obslugi wiadomosci czatu
@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket) -> None:
    token = websocket.query_params.get("token", "")
    user = decode_access_token(token) if token != "" else None
    if user is None:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    try:
        while True:
            dane = await websocket.receive_json()
            pytanie = str(dane.get("query", "")).strip()
            sesja = str(dane.get("session_id", "ws-default")).strip()
            if sesja == "":
                sesja = "ws-default"

            if pytanie == "":
                await websocket.send_json({"error": "Pole 'query' jest wymagane."})
                continue

            kategoria = dane.get("category")
            if isinstance(kategoria, str):
                kategoria = kategoria.strip()
                if kategoria == "" or kategoria.lower() == "all":
                    kategoria = None
            else:
                kategoria = None

            await websocket.send_json({"type": "status", "message": "Przeszukiwanie bazy wiedzy..."})
            odpowiedz = await process_chat(pytanie, sesja, category=kategoria)
            await websocket.send_json({"type": "result", "data": odpowiedz.model_dump(mode="json")})
    except WebSocketDisconnect:
        return


# pobranie historii rozmowy dla danej sesji
@router.get("/sessions/{session_id}", response_model=list[ChatMessageInfo])
async def get_session_history(
    session_id: str, current_user: UserInfo = Depends(get_current_user)
) -> list[ChatMessageInfo]:
    return store.get_session_messages(session_id)
