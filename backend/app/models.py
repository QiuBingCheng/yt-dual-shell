"""資料表定義。所有時間皆以「不含時區的 UTC」儲存。"""

from datetime import datetime, timezone

from pydantic import NaiveDatetime
from sqlalchemy import text
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Channel(SQLModel, table=True):
    __tablename__ = "channels"

    id: str = Field(primary_key=True)
    title: str
    handle: str | None = None
    mode: str = Field(index=True)  # 'learning' | 'entertainment'
    filter_shorts: bool = Field(default=True, sa_column_kwargs={"server_default": text("1")})
    last_synced_at: NaiveDatetime | None = None
    created_at: NaiveDatetime = Field(
        default_factory=utcnow,
        sa_column_kwargs={"server_default": text("CURRENT_TIMESTAMP")},
    )


class Video(SQLModel, table=True):
    __tablename__ = "videos"

    id: str = Field(primary_key=True)
    channel_id: str = Field(foreign_key="channels.id", ondelete="CASCADE", index=True)
    title: str
    thumbnail_url: str
    published_at: NaiveDatetime = Field(index=True)
    is_short: bool = Field(default=False, sa_column_kwargs={"server_default": text("0")})
    is_watched: bool = Field(default=False, sa_column_kwargs={"server_default": text("0")})
    is_saved: bool = Field(default=False, sa_column_kwargs={"server_default": text("0")})


class VideoSummary(SQLModel, table=True):
    """預留給日後的 AI 摘要功能，MVP 僅建表。"""

    __tablename__ = "video_summaries"

    video_id: str = Field(primary_key=True, foreign_key="videos.id", ondelete="CASCADE")
    summary_md: str | None = None
    worth_watching_score: int | None = None
    created_at: NaiveDatetime = Field(default_factory=utcnow)


class AppSetting(SQLModel, table=True):
    __tablename__ = "app_settings"

    key: str = Field(primary_key=True)
    value: str | None = None
