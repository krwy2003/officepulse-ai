from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.dependencies import store
from app.schemas.auth import UserInfo
from app.schemas.chat import ChatMessageInfo, ChatRequest, ChatResponse
from app.services.auth import decode_access_token, get_current_user
from app.services.rag import build_random_suggestions, process_chat

router = APIRouter(tags=["Chat"])


@router.get("/chat/suggestions", response_model=list[str])
async def get_chat_suggestions(
    limit: int = 4,
    current_user: UserInfo = Depends(get_current_user),
) -> list[str]:
    clamped = max(1, min(limit, 10))
    return build_random_suggestions(clamped)


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, current_user: UserInfo = Depends(get_current_user)) -> ChatResponse:
    return await process_chat(request.query.strip(), request.session_id.strip())


@router.websocket("/ws/chat")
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
            response = await process_chat(query, session_id)
            await websocket.send_json({"type": "result", "data": response.model_dump(mode="json")})
    except WebSocketDisconnect:
        return


@router.get("/sessions/{session_id}", response_model=list[ChatMessageInfo])
async def get_session_history(
    session_id: str, current_user: UserInfo = Depends(get_current_user)
) -> list[ChatMessageInfo]:
    return store.get_session_messages(session_id)
