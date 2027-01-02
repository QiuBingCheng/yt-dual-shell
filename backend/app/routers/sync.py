from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from ..database import get_session
from ..models import Channel
from ..schemas import SyncRequest, SyncStatus
from ..services import sync_job

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.post("", response_model=SyncStatus, status_code=202)
async def start_sync(
    channel_id: str | None = None,
    body: SyncRequest | None = None,
    session: Session = Depends(get_session),
):
    """在背景同步單一頻道（query 或 body 帶 channel_id）或全部頻道，立即回傳。"""
    target = channel_id or (body.channel_id if body else None)
    if target:
        if session.get(Channel, target) is None:
            raise HTTPException(404, "找不到這個頻道")
        ids = [target]
    else:
        ids = list(session.exec(select(Channel.id)))
    return sync_job.start(ids)


@router.get("", response_model=SyncStatus)
async def sync_status():
    """目前（或最近一次）同步的進度。"""
    return sync_job.get_status()
