from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.schemas.auth import UserInfo
from app.schemas.tickets import TicketCreate, TicketInfo, TicketStatusUpdate, TicketUpdate
from app.services.auth import get_current_user, require_content_manager

router = APIRouter(prefix="/tickets", tags=["Tickets CRUD"])


# dodawanie nowego zgloszenia wsparcia
@router.post("", response_model=TicketInfo, status_code=201)
async def create_ticket(
    ticket: TicketCreate, current_user: UserInfo = Depends(get_current_user)
) -> TicketInfo:
    tytul = ticket.title.strip()
    opis = ticket.description.strip()
    if len(tytul) < 3 or len(opis) < 5:
        raise HTTPException(status_code=400, detail="Podaj tytuł oraz opis zgłoszenia.")

    return store.create_ticket(
        session_id=ticket.session_id,
        title=tytul,
        description=opis,
        target_team=ticket.target_team.strip(),
        priority=ticket.priority,
        created_by=current_user.username,
    )


# pobranie listy wszystkich zgloszen
@router.get("", response_model=list[TicketInfo])
async def list_tickets(current_user: UserInfo = Depends(get_current_user)) -> list[TicketInfo]:
    return store.list_tickets()


# pobranie pojedynczego zgloszenia po ID
@router.get("/{ticket_id}", response_model=TicketInfo)
async def get_ticket(ticket_id: str, current_user: UserInfo = Depends(get_current_user)) -> TicketInfo:
    zgloszenie = store.get_ticket(ticket_id)
    if zgloszenie is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return zgloszenie


# edycja zgloszenia (pracownik moze edytowac tylko swoje, a admin wszystkie)
@router.put("/{ticket_id}", response_model=TicketInfo)
async def update_ticket(
    ticket_id: str,
    payload: TicketUpdate,
    current_user: UserInfo = Depends(get_current_user),
) -> TicketInfo:
    istniejace = store.get_ticket(ticket_id)
    if istniejace is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")

    if current_user.role not in ["admin", "hr"]:
        if istniejace.created_by.lower() != current_user.username.lower():
            raise HTTPException(status_code=403, detail="Możesz edytować tylko własne zgłoszenia.")
        if payload.status is not None and payload.status != istniejace.status:
            raise HTTPException(status_code=403, detail="Tylko administrator lub HR może zmieniać status zgłoszenia.")

    nowy_tytul = payload.title.strip() if payload.title is not None else None
    nowy_opis = payload.description.strip() if payload.description is not None else None
    nowy_zespol = payload.target_team.strip() if payload.target_team is not None else None

    zaktualizowane = store.update_ticket(
        ticket_id=ticket_id,
        title=nowy_tytul,
        description=nowy_opis,
        target_team=nowy_zespol,
        priority=payload.priority,
        status=payload.status,
    )
    if zaktualizowane is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return zaktualizowane


# zmiana samego statusu zgloszenia przez administratora
@router.patch("/{ticket_id}", response_model=TicketInfo)
async def update_ticket_status(
    ticket_id: str,
    payload: TicketStatusUpdate,
    current_user: UserInfo = Depends(require_content_manager),
) -> TicketInfo:
    if payload.status not in ["open", "in_progress", "resolved"]:
        raise HTTPException(status_code=400, detail="Nieprawidłowy status zgłoszenia.")

    zaktualizowane = store.update_ticket(ticket_id=ticket_id, status=payload.status)
    if zaktualizowane is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return zaktualizowane


# usuwanie zgloszenia
@router.delete("/{ticket_id}")
async def delete_ticket(ticket_id: str, current_user: UserInfo = Depends(get_current_user)) -> dict[str, str]:
    istniejace = store.get_ticket(ticket_id)
    if istniejace is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")

    if current_user.role not in ["admin", "hr"] and istniejace.created_by.lower() != current_user.username.lower():
        raise HTTPException(status_code=403, detail="Możesz usunąć tylko własne zgłoszenie.")

    store.delete_ticket(ticket_id)
    return {"message": "Zgłoszenie zostało usunięte."}
