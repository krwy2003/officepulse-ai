from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.schemas.auth import UserInfo
from app.schemas.tickets import TicketCreate, TicketInfo, TicketStatusUpdate, TicketUpdate
from app.services.auth import get_current_user, require_admin

router = APIRouter(prefix="/tickets", tags=["Tickets CRUD"])


@router.post("", response_model=TicketInfo, status_code=201)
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


@router.get("", response_model=list[TicketInfo])
async def list_tickets(current_user: UserInfo = Depends(get_current_user)) -> list[TicketInfo]:
    return store.list_tickets()


@router.get("/{ticket_id}", response_model=TicketInfo)
async def get_ticket(ticket_id: str, current_user: UserInfo = Depends(get_current_user)) -> TicketInfo:
    ticket = store.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return ticket


@router.put("/{ticket_id}", response_model=TicketInfo)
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


@router.patch("/{ticket_id}", response_model=TicketInfo)
async def update_ticket_status(
    ticket_id: str,
    payload: TicketStatusUpdate,
    current_user: UserInfo = Depends(require_admin),
) -> TicketInfo:
    updated = store.update_ticket(ticket_id=ticket_id, status=payload.status)
    if not updated:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    return updated


@router.delete("/{ticket_id}")
async def delete_ticket(ticket_id: str, current_user: UserInfo = Depends(get_current_user)) -> dict[str, str]:
    existing = store.get_ticket(ticket_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Nie znaleziono zgłoszenia.")
    if current_user.role != "admin" and existing.created_by.lower() != current_user.username.lower():
        raise HTTPException(status_code=403, detail="Możesz usunąć wyłącznie własne zgłoszenie.")
    store.delete_ticket(ticket_id)
    return {"message": "Zgłoszenie zostało usunięte."}
