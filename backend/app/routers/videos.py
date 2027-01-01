from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, col, or_, select

from ..database import get_session
from ..models import Channel, Video
from ..schemas import Mode, VideoRead, VideoUpdate

router = APIRouter(prefix="/api/videos", tags=["videos"])


def _to_read(video: Video, channel_title: str) -> VideoRead:
    return VideoRead(**video.model_dump(), channel_title=channel_title)


@router.get("", response_model=list[VideoRead])
def list_videos(
    mode: Mode | None = None,
    watched: bool | None = None,
    hide_shorts: bool = True,
    saved_only: bool = False,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    statement = (
        select(Video, Channel.title)
        .join(Channel, col(Video.channel_id) == col(Channel.id))
        .order_by(col(Video.published_at).desc(), col(Video.id))
    )
    if mode:
        statement = statement.where(Channel.mode == mode)
    if watched is not None:
        statement = statement.where(Video.is_watched == watched)
    if saved_only:
        statement = statement.where(col(Video.is_saved).is_(True))

    # hide_shorts=true：全部隱藏；false：仍尊重各頻道的 filter_shorts
    not_short = col(Video.is_short).is_(False)
    if hide_shorts:
        statement = statement.where(not_short)
    else:
        statement = statement.where(or_(not_short, col(Channel.filter_shorts).is_(False)))

    rows = session.exec(statement.offset(offset).limit(limit)).all()
    return [_to_read(video, title) for video, title in rows]


@router.patch("/{video_id}", response_model=VideoRead)
def update_video(video_id: str, body: VideoUpdate, session: Session = Depends(get_session)):
    video = session.get(Video, video_id)
    if video is None:
        raise HTTPException(404, "找不到這支影片")
    video.sqlmodel_update(body.model_dump(exclude_none=True))
    session.add(video)
    session.commit()
    session.refresh(video)
    channel = session.get(Channel, video.channel_id)
    return _to_read(video, channel.title)
