"""抓取 YouTube RSS Feed、寫入新影片並偵測 Shorts；RSS 失敗時改讀網頁。"""

import asyncio
import logging
from datetime import datetime

import feedparser
import httpx
from sqlmodel import Session, col, select

from ..models import Channel, Video, utcnow
from ..schemas import ChannelSyncResult
from .page_fallback import PageError, fetch_video_details, list_channel_videos
from .resolver import HEADERS, VIDEO_ID_RE, YOUTUBE

logger = logging.getLogger(__name__)

FEED_URL = f"{YOUTUBE}/feeds/videos.xml"
RETRY_DELAYS = (0, 1)  # 秒；仍失敗就改用網頁備援

# 同一時間只跑一個同步，避免重複插入相同 video_id
_sync_lock = asyncio.Lock()


class FeedError(Exception):
    pass


def parse_feed(content: bytes) -> list[dict]:
    feed = feedparser.parse(content)
    if feed.bozo and not feed.entries:
        raise FeedError("RSS 內容無法解析")

    videos = []
    for entry in feed.entries:
        video_id = entry.get("yt_videoid", "")
        published = entry.get("published_parsed")
        if not VIDEO_ID_RE.fullmatch(video_id) or not published:
            continue
        thumbnails = entry.get("media_thumbnail") or [{}]
        videos.append(
            {
                "id": video_id,
                "title": entry.get("title", video_id),
                "thumbnail_url": thumbnails[0].get("url")
                or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
                "published_at": datetime(*published[:6]),  # feedparser 已轉為 UTC
            }
        )
    return videos


async def _fetch_feed(client: httpx.AsyncClient, channel_id: str) -> list[dict]:
    # YouTube 的 RSS 端點常暫時回 404/500/503，重試一次
    error = ""
    for delay in RETRY_DELAYS:
        await asyncio.sleep(delay)
        try:
            response = await client.get(
                FEED_URL, params={"channel_id": channel_id}, follow_redirects=True
            )
        except httpx.HTTPError as exc:
            error = f"連線失敗：{type(exc).__name__}"
            continue
        if response.status_code == 200:
            return parse_feed(response.content)
        error = f"RSS 回應 HTTP {response.status_code}"
    raise FeedError(error)


async def is_short_video(client: httpx.AsyncClient, video_id: str) -> bool:
    """/shorts/{id} 回 200 代表 Shorts；重導向或任何錯誤都視為一般影片。"""
    try:
        response = await client.head(
            f"{YOUTUBE}/shorts/{video_id}", follow_redirects=False, timeout=8
        )
    except Exception:  # 偵測失敗不可中斷整批同步
        logger.warning("Shorts 偵測失敗：%s", video_id, exc_info=True)
        return False
    return response.status_code == 200


def _existing_ids(session: Session, ids: list[str]) -> set[str]:
    return set(session.exec(select(Video.id).where(col(Video.id).in_(ids))))


async def _new_videos(
    client: httpx.AsyncClient, session: Session, channel_id: str
) -> list[dict]:
    """取得資料庫裡還沒有的影片：優先用 RSS，失敗才讀網頁。"""
    try:
        entries = await _fetch_feed(client, channel_id)
    except FeedError as feed_error:
        logger.info("頻道 %s 改用網頁備援：%s", channel_id, feed_error)
        try:
            listed = await list_channel_videos(client, channel_id)
            existing = _existing_ids(session, [video_id for video_id, _ in listed])
            # 只對新影片讀播放頁
            return await fetch_video_details(
                client, [v for v in dict(listed).items() if v[0] not in existing]
            )
        except PageError as page_error:
            raise FeedError(f"{feed_error}；備援也失敗：{page_error}") from page_error

    existing = _existing_ids(session, [e["id"] for e in entries])
    return list({e["id"]: e for e in entries if e["id"] not in existing}.values())


async def _sync_one(
    client: httpx.AsyncClient, session: Session, channel_id: str
) -> ChannelSyncResult | None:
    channel = session.get(Channel, channel_id)
    if channel is None:
        return None
    result = ChannelSyncResult(channel_id=channel_id, title=channel.title)

    try:
        fresh = await _new_videos(client, session, channel_id)

        limit = asyncio.Semaphore(5)

        async def detect(video_id: str) -> bool:
            async with limit:
                return await is_short_video(client, video_id)

        shorts = await asyncio.gather(*(detect(e["id"]) for e in fresh))

        # 網路請求期間頻道可能已被刪除
        session.expire_all()
        channel = session.get(Channel, channel_id)
        if channel is None:
            return None
        for entry, is_short in zip(fresh, shorts):
            session.add(Video(channel_id=channel_id, is_short=is_short, **entry))
        channel.last_synced_at = utcnow()
        session.add(channel)
        session.commit()
        result.new_videos = len(fresh)
    except FeedError as exc:
        result.error = str(exc)
    except Exception as exc:  # 單一頻道失敗不影響其他頻道
        session.rollback()
        logger.exception("同步頻道 %s 失敗", channel_id)
        result.error = f"同步失敗：{type(exc).__name__}"
    return result


async def sync_channels(session: Session, channel_ids: list[str]) -> list[ChannelSyncResult]:
    results = []
    async with _sync_lock:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15) as client:
            for channel_id in channel_ids:
                if result := await _sync_one(client, session, channel_id):
                    results.append(result)
    return results
