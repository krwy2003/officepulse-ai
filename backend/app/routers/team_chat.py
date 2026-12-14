from typing import Optional
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.schemas.auth import UserInfo
from app.schemas.team_chat import (
    ColleagueInfo,
    MarkReadRequest,
    TeamMessageCreate,
    TeamMessageInfo,
    UnreadSummary,
)
from app.services.auth import get_current_user

router = APIRouter(prefix="/team-chat", tags=["Team Chat"])


# pobranie podstawowej listy wspolpracownikow do rozmow prywatnych (dostepne dla kazdego zalogowanego)
@router.get("/users", response_model=list[ColleagueInfo])
async def list_colleagues(current_user: UserInfo = Depends(get_current_user)) -> list[ColleagueInfo]:
    wszyscy = store.list_users()
    wynik = []
    for u in wszyscy:
        wynik.append(
            ColleagueInfo(
                username=u.username,
                full_name=u.full_name,
                department=u.department,
                role=u.role,
            )
        )
    return wynik


# pobranie wiadomosci z kanalu zespolowego albo z rozmowy prywatnej z wybranym pracownikiem
@router.get("/messages", response_model=list[TeamMessageInfo])
async def list_team_messages(
    channel: str = "ogólny",
    direct_with: Optional[str] = None,
    limit: int = 100,
    current_user: UserInfo = Depends(get_current_user),
) -> list[TeamMessageInfo]:
    if limit < 1:
        limit = 1
    if limit > 200:
        limit = 200

    rozmowca = direct_with.strip() if direct_with is not None else None
    if rozmowca == "":
        rozmowca = None

    return store.list_team_messages(
        channel=channel.strip() or "ogólny",
        direct_with=rozmowca,
        current_username=current_user.username,
        limit=limit,
    )


# wyslanie nowej wiadomosci na kanal dzialowy albo bezposrednio do innego pracownika
@router.post("/messages", response_model=TeamMessageInfo, status_code=201)
async def send_team_message(
    payload: TeamMessageCreate,
    current_user: UserInfo = Depends(get_current_user),
) -> TeamMessageInfo:
    tresc = payload.content.strip()
    if tresc == "":
        raise HTTPException(status_code=400, detail="Wiadomość nie może być pusta.")

    odbiorca = payload.recipient_username.strip() if payload.recipient_username is not None else None
    if odbiorca == "":
        odbiorca = None

    if odbiorca is not None:
        istniejacy = store.get_user_with_hash(odbiorca)
        if istniejacy is None:
            raise HTTPException(status_code=404, detail="Nie znaleziono wybranego pracownika.")
        odbiorca = istniejacy[0].username
        kanal = "direct"
    else:
        kanal = payload.channel.strip() or "ogólny"

    return store.create_team_message(
        channel=kanal,
        sender_username=current_user.username,
        sender_name=current_user.full_name,
        content=tresc,
        recipient_username=odbiorca,
    )


# usuniecie wiadomosci z komunikatora (nadawca lub administrator)
@router.delete("/messages/{message_id}")
async def delete_team_message(
    message_id: str,
    current_user: UserInfo = Depends(get_current_user),
) -> dict[str, str]:
    msg = store.get_team_message(message_id)
    if msg is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono wiadomości.")

    if current_user.role != "admin" and msg.sender_username.lower() != current_user.username.lower():
        raise HTTPException(status_code=403, detail="Możesz usunąć tylko własną wiadomość.")

    store.delete_team_message(message_id)
    return {"message": "Wiadomość została usunięta."}


# pobranie licznika i listy nieprzeczytanych wiadomosci do powiadomien w interfejsie
@router.get("/unread", response_model=UnreadSummary)
async def get_unread_messages(
    current_user: UserInfo = Depends(get_current_user),
) -> UnreadSummary:
    return store.get_unread_team_summary(current_user.username)


# oznaczenie wiadomosci w wybranym kanale lub rozmowie 1-na-1 jako odczytanych (status Seen)
@router.post("/read")
async def mark_messages_as_read(
    payload: MarkReadRequest,
    current_user: UserInfo = Depends(get_current_user),
) -> dict[str, int]:
    rozmowca = payload.direct_with.strip() if payload.direct_with is not None else None
    if rozmowca == "":
        rozmowca = None

    kanal = payload.channel.strip() if payload.channel is not None else None
    if kanal == "":
        kanal = None

    ile = store.mark_team_messages_read(
        reader_username=current_user.username,
        channel=kanal,
        direct_with=rozmowca,
    )
    return {"marked_read": ile}
