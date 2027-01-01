"""RSS 失敗時的備援：改讀一般網頁。

1. 頻道「影片」分頁：HTML 內嵌的 ytInitialData JSON 列出最新影片的 ID 與標題。
2. 該頁只有「3 天前」這類相對時間，所以每支新影片再讀一次播放頁取得發布時間。

「影片」分頁本身不含 Shorts。YouTube 改版時這裡最可能失效。
"""

import asyncio
import json
import logging
import re
from datetime import datetime, timezone

import httpx

from .resolver import VIDEO_ID_RE, YOUTUBE

logger = logging.getLogger(__name__)

MAX_VIDEOS = 15  # 與 RSS 提供的數量一致


class PageError(Exception):
    pass


def _find_all(node, key: str):
    if isinstance(node, dict):
        for name, value in node.items():
            if name == key:
                yield value
            else:
                yield from _find_all(value, key)
    elif isinstance(node, list):
        for item in node:
            yield from _find_all(item, key)


def parse_videos_tab(page: str) -> list[tuple[str, str]]:
    """回傳「影片」分頁上的 (video_id, title)，由新到舊。"""
    match = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
    if not match:
        raise PageError("頻道頁找不到影片資料")
    try:
        data = json.loads(match.group(1))
        tabs = data["contents"]["twoColumnBrowseResultsRenderer"]["tabs"]
    except (ValueError, KeyError) as exc:
        raise PageError("頻道頁格式無法解析") from exc

    selected = next(
        (t["tabRenderer"] for t in tabs if t.get("tabRenderer", {}).get("selected")), None
    )
    url = (
        (selected or {})
        .get("endpoint", {})
        .get("commandMetadata", {})
        .get("webCommandMetadata", {})
        .get("url", "")
    )
    # 沒有影片分頁的頻道會被導到首頁，首頁可能混有其他頻道的影片
    if not url.endswith("/videos"):
        return []

    videos = []
    for item in _find_all(selected.get("content", {}), "lockupViewModel"):
        video_id = item.get("contentId", "")
        title = (
            item.get("metadata", {})
            .get("lockupMetadataViewModel", {})
            .get("title", {})
            .get("content")
        )
        # 會員限定影片無法在嵌入播放器播放
        members_only = "MEMBERS_ONLY" in json.dumps(item)
        if VIDEO_ID_RE.fullmatch(video_id) and title and not members_only:
            videos.append((video_id, title))
    return videos[:MAX_VIDEOS]


def parse_publish_date(page: str) -> datetime | None:
    """播放頁的發布時間（naive UTC）。尚未首播的影片回傳 None。"""
    if '"isUpcoming":true' in page:
        return None
    match = re.search(r'itemprop="datePublished" content="([^"]+)"', page)
    if not match:
        return None
    try:
        published = datetime.fromisoformat(match.group(1))
    except ValueError:
        return None
    if published.tzinfo:
        published = published.astimezone(timezone.utc).replace(tzinfo=None)
    return published


async def list_channel_videos(
    client: httpx.AsyncClient, channel_id: str
) -> list[tuple[str, str]]:
    try:
        response = await client.get(
            f"{YOUTUBE}/channel/{channel_id}/videos", follow_redirects=True
        )
    except httpx.HTTPError as exc:
        raise PageError(f"頻道頁連線失敗：{type(exc).__name__}") from exc
    if response.status_code != 200:
        raise PageError(f"頻道頁回應 HTTP {response.status_code}")
    return parse_videos_tab(response.text)


async def fetch_video_details(
    client: httpx.AsyncClient, videos: list[tuple[str, str]]
) -> list[dict]:
    """補上發布時間。讀取失敗的影片略過，下次同步會再試。"""
    limit = asyncio.Semaphore(3)

    async def detail(video_id: str, title: str) -> dict | None:
        async with limit:
            try:
                response = await client.get(
                    f"{YOUTUBE}/watch", params={"v": video_id}, follow_redirects=True
                )
            except httpx.HTTPError:
                logger.warning("讀取影片頁失敗：%s", video_id, exc_info=True)
                return None
        published = parse_publish_date(response.text) if response.status_code == 200 else None
        if published is None:
            return None
        return {
            "id": video_id,
            "title": title,
            "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
            "published_at": published,
        }

    results = await asyncio.gather(*(detail(*video) for video in videos))
    entries = [entry for entry in results if entry]
    if videos and not entries:
        raise PageError("讀不到任何影片的發布時間")
    return entries
