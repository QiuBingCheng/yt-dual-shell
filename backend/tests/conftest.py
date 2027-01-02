"""測試共用設定：使用臨時資料庫、不連網。"""

import os
import tempfile
from pathlib import Path

# 必須在匯入 app 之前設定，否則會寫到真正的 data/yt_shell.db
os.environ["DATABASE_PATH"] = str(Path(tempfile.mkdtemp()) / "test.db")
os.environ["ALLOWED_HOSTS"] = "localhost,127.0.0.1"

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from app.database import engine, init_db
from app.main import app
from app.schemas import SyncStatus
from app.services import rss_sync, sync_job


@pytest.fixture(autouse=True)
def fresh_database():
    SQLModel.metadata.drop_all(engine)
    init_db()
    sync_job._status = SyncStatus()


@pytest.fixture
def client():
    with TestClient(app, base_url="http://localhost") as test_client:
        yield test_client


class FakeYouTube:
    """假的 YouTube：測試只需設定各頻道有哪些影片、哪裡壞掉。"""

    def __init__(self):
        self.feeds: dict[str, list[str]] = {}  # channel_id -> RSS 上的影片
        self.pages: dict[str, list[str]] = {}  # channel_id -> 「影片」分頁上的影片
        self.shorts: set[str] = set()
        self.requests: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append(f"{request.method} {request.url}")
        if path == "/feeds/videos.xml":
            ids = self.feeds.get(request.url.params["channel_id"])
            return httpx.Response(503) if ids is None else httpx.Response(200, text=feed_xml(ids))
        if path.startswith("/shorts/"):
            return httpx.Response(200 if path.split("/")[-1] in self.shorts else 303)
        if path.endswith("/videos"):
            ids = self.pages.get(path.split("/")[-2])
            return httpx.Response(503) if ids is None else httpx.Response(200, text=videos_tab(ids))
        if path == "/watch":
            return httpx.Response(
                200, text='<meta itemprop="datePublished" content="2026-12-01T08:00:00-08:00">'
            )
        raise AssertionError(f"未預期的請求：{request.url}")


def feed_xml(ids: list[str]) -> str:
    entries = "".join(
        f"<entry><yt:videoId>{video_id}</yt:videoId><title>標題 {video_id}</title>"
        f"<published>2026-12-{day:02d}T00:00:00+00:00</published></entry>"
        for day, video_id in enumerate(ids, start=1)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom" '
        f'xmlns:yt="http://www.youtube.com/xml/schemas/2015">{entries}</feed>'
    )


def videos_tab(ids: list[str], url: str = "/@someone/videos") -> str:
    import json

    items = [
        {
            "richItemRenderer": {
                "content": {
                    "lockupViewModel": {
                        "contentId": video_id,
                        "metadata": {
                            "lockupMetadataViewModel": {"title": {"content": f"標題 {video_id}"}}
                        },
                    }
                }
            }
        }
        for video_id in ids
    ]
    tab = {
        "selected": True,
        "endpoint": {"commandMetadata": {"webCommandMetadata": {"url": url}}},
        "content": {"richGridRenderer": {"contents": items}},
    }
    data = {"contents": {"twoColumnBrowseResultsRenderer": {"tabs": [{"tabRenderer": tab}]}}}
    return f"<script>var ytInitialData = {json.dumps(data)};</script>"


@pytest.fixture
def youtube(monkeypatch):
    fake = FakeYouTube()
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        rss_sync.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(fake.handler), **kwargs),
    )
    monkeypatch.setattr(rss_sync, "RETRY_DELAYS", (0,))
    return fake
