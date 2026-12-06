from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import store
from app.schemas.auth import UserInfo
from app.schemas.system import QueryLogInfo
from app.services.auth import require_admin

router = APIRouter(prefix="/logs", tags=["Audit CRUD"])


@router.get("", response_model=list[QueryLogInfo])
async def list_query_logs(current_user: UserInfo = Depends(require_admin)) -> list[QueryLogInfo]:
    return store.list_query_logs()


@router.delete("/{log_id}")
async def delete_query_log(log_id: str, current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    if not store.delete_query_log(log_id):
        raise HTTPException(status_code=404, detail="Nie znaleziono wpisu w logach.")
    return {"message": "Wpis logu został usunięty."}


@router.delete("")
async def clear_query_logs(current_user: UserInfo = Depends(require_admin)) -> dict[str, str]:
    cnt = store.clear_query_logs()
    return {"message": f"Wyczyszczono logi zapytań ({cnt} wpisów)."}
