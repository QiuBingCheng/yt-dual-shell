"""API 的 request / response 格式。"""

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

Mode = Literal["learning", "entertainment"]

CHANNEL_ID_PATTERN = r"^UC[A-Za-z0-9_-]{22}$"

# DB 內是 naive UTC，輸出時補上時區，瀏覽器才不會當成本地時間
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda v: v.replace(tzinfo=timezone.utc).isoformat(), return_type=str),
]


class ResolveRequest(BaseModel):
    input: str = Field(min_length=1, max_length=500)


class ResolveResponse(BaseModel):
    channel_id: str
    title: str
    handle: str | None = None


class ChannelCreate(BaseModel):
    channel_id: str = Field(pattern=CHANNEL_ID_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    handle: str | None = Field(default=None, max_length=100)
    mode: Mode
    filter_shorts: bool = True


class ChannelUpdate(BaseModel):
    mode: Mode | None = None
    filter_shorts: bool | None = None


class ChannelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    handle: str | None
    mode: Mode
    filter_shorts: bool
    last_synced_at: UtcDatetime | None
    created_at: UtcDatetime


class SyncRequest(BaseModel):
    channel_id: str | None = None


class ChannelSyncResult(BaseModel):
    channel_id: str
    title: str
    new_videos: int = 0
    error: str | None = None


class SyncStatus(BaseModel):
    running: bool = False
    total: int = 0
    done: int = 0
    current: str | None = None  # 正在處理的頻道名稱
    new_videos: int = 0
    channels: list[ChannelSyncResult] = []


class ChannelCreateResponse(BaseModel):
    channel: ChannelRead
    sync: ChannelSyncResult


class VideoRead(BaseModel):
    id: str
    channel_id: str
    channel_title: str
    title: str
    thumbnail_url: str
    published_at: UtcDatetime
    is_short: bool
    is_watched: bool
    is_saved: bool


class VideoUpdate(BaseModel):
    is_watched: bool | None = None
    is_saved: bool | None = None
