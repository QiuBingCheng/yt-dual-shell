from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from ..database import get_session
from ..models import Channel
from ..schemas import SyncRequest, SyncResponse
from ..services.rss_sync import sync_channels

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.post("", response_model=SyncResponse)
async def sync(
    channel_id: str | None = None,
    body: SyncRequest | None = None,
    session: Session = Depends(get_session),
):
    """同步單一頻道（query 或 body 帶 channel_id）或全部頻道。"""
    target = channel_id or (body.channel_id if body else None)
    if target:
        if session.get(Channel, target) is None:
            raise HTTPException(404, "找不到這個頻道")
        ids = [target]
    else:
        ids = list(session.exec(select(Channel.id)))
    results = await sync_channels(session, ids)
    return SyncResponse(new_videos=sum(r.new_videos for r in results), channels=results)
