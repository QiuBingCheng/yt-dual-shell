from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, func, select

from ..database import get_session
from ..models import Channel
from ..schemas import (
    ChannelCreate,
    ChannelCreateResponse,
    ChannelRead,
    ChannelSyncResult,
    ChannelUpdate,
    Mode,
    ResolveRequest,
    ResolveResponse,
)
from ..services.resolver import ResolveError, resolve_channel
from ..services.rss_sync import sync_channels

router = APIRouter(prefix="/api/channels", tags=["channels"])


def _get_or_404(session: Session, channel_id: str) -> Channel:
    channel = session.get(Channel, channel_id)
    if channel is None:
        raise HTTPException(404, "找不到這個頻道")
    return channel


@router.post("/resolve", response_model=ResolveResponse)
async def resolve(body: ResolveRequest):
    try:
        return await resolve_channel(body.input)
    except ResolveError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("", response_model=list[ChannelRead])
def list_channels(mode: Mode | None = None, session: Session = Depends(get_session)):
    statement = select(Channel).order_by(func.lower(col(Channel.title)))
    if mode:
        statement = statement.where(Channel.mode == mode)
    return session.exec(statement).all()


@router.post("", response_model=ChannelCreateResponse, status_code=201)
async def create_channel(body: ChannelCreate, session: Session = Depends(get_session)):
    if session.get(Channel, body.channel_id):
        raise HTTPException(409, "這個頻道已經在追蹤清單中")
    channel = Channel(id=body.channel_id, **body.model_dump(exclude={"channel_id"}))
    session.add(channel)
    try:
        session.commit()
    except IntegrityError as exc:
        raise HTTPException(409, "這個頻道已經在追蹤清單中") from exc

    # 同步失敗不影響新增，錯誤訊息放在回應的 sync.error
    results = await sync_channels(session, [body.channel_id])
    channel = _get_or_404(session, body.channel_id)
    sync = results[0] if results else ChannelSyncResult(channel_id=channel.id, title=channel.title)
    return ChannelCreateResponse(channel=ChannelRead.model_validate(channel), sync=sync)


@router.patch("/{channel_id}", response_model=ChannelRead)
def update_channel(
    channel_id: str, body: ChannelUpdate, session: Session = Depends(get_session)
):
    channel = _get_or_404(session, channel_id)
    channel.sqlmodel_update(body.model_dump(exclude_none=True))
    session.add(channel)
    session.commit()
    session.refresh(channel)
    return channel


@router.delete("/{channel_id}", status_code=204)
def delete_channel(channel_id: str, session: Session = Depends(get_session)):
    session.delete(_get_or_404(session, channel_id))
    session.commit()  # 影片與摘要由 ON DELETE CASCADE 一併刪除
    return Response(status_code=204)
