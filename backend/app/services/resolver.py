"""不使用 API Key，把使用者輸入解析成 channel_id / 標題 / handle。

只會對 youtube.com 發送請求：使用者輸入僅用來抽出 ID / handle，
實際抓取的網址一律由本模組重新組出。
"""

import html
import json
import re
from urllib.parse import parse_qs, quote, unquote, urlsplit

import httpx

YOUTUBE = "https://www.youtube.com"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    # 避免歐盟地區被導向 cookie 同意頁
    "Cookie": "SOCS=CAI",
}

YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
CHANNEL_ID_RE = re.compile(r"UC[A-Za-z0-9_-]{22}")
VIDEO_ID_RE = re.compile(r"[A-Za-z0-9_-]{11}")

PAGE_CHANNEL_ID_PATTERNS = (
    r'"externalId":"(UC[\w-]{22})"',
    r'<meta itemprop="(?:channelId|identifier)" content="(UC[\w-]{22})"',
    r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"',
)


class ResolveError(Exception):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


def classify_input(raw: str) -> tuple[str, str]:
    """回傳 (類型, 值)。類型：channel_id / path / video。"""
    text = raw.strip()
    if CHANNEL_ID_RE.fullmatch(text):
        return "channel_id", text
    if text.startswith("@"):
        return "path", _handle_path(text)

    if "://" not in text:
        text = f"https://{text}"
    try:
        parts = urlsplit(text)
        host = (parts.hostname or "").lower()
    except ValueError as exc:
        raise ResolveError("無法辨識的網址") from exc

    segments = [unquote(s) for s in parts.path.split("/") if s]

    if host == "youtu.be":
        return _video(segments[0] if segments else "")
    if host not in YOUTUBE_HOSTS:
        raise ResolveError("請輸入 YouTube 頻道網址、@handle 或影片網址")
    if not segments:
        raise ResolveError("網址中沒有頻道或影片資訊")

    first = segments[0]
    if first.startswith("@"):
        return "path", _handle_path(first)
    if first == "watch":
        return _video(parse_qs(parts.query).get("v", [""])[0])
    if len(segments) >= 2:
        if first in {"shorts", "live", "embed"}:
            return _video(segments[1])
        if first == "channel" and CHANNEL_ID_RE.fullmatch(segments[1]):
            return "channel_id", segments[1]
        if first in {"c", "user"}:
            return "path", f"/{first}/{quote(segments[1], safe='')}"
    raise ResolveError("不支援的 YouTube 網址格式")


def _handle_path(handle: str) -> str:
    name = handle.removeprefix("@")
    if not name or not re.fullmatch(r"[\w.\-·]+", name):
        raise ResolveError("@handle 格式不正確")
    return f"/@{quote(name)}"


def _video(video_id: str) -> tuple[str, str]:
    if not VIDEO_ID_RE.fullmatch(video_id):
        raise ResolveError("影片網址中的 video_id 不正確")
    return "video", video_id


def parse_channel_page(page: str) -> tuple[str, str, str | None]:
    """從頻道頁 HTML 取出 (channel_id, title, handle)。"""
    channel_id = None
    for pattern in PAGE_CHANNEL_ID_PATTERNS:
        if match := re.search(pattern, page):
            channel_id = match.group(1)
            break
    if not channel_id:
        raise ResolveError("在頁面中找不到頻道 ID（YouTube 版面可能已變更）", 502)

    title_match = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    if title_match:
        title = html.unescape(title_match.group(1))
    else:
        title_match = re.search(r"<title>(.*?)</title>", page, re.S)
        title = (
            html.unescape(title_match.group(1)).removesuffix(" - YouTube").strip()
            if title_match
            else ""
        )

    handle_match = re.search(r'"vanityChannelUrl":"https?://www\.youtube\.com/(@[^"/]+)"', page)
    handle = unquote(_json_string(handle_match.group(1))) if handle_match else None
    return channel_id, title or channel_id, handle


def _json_string(value: str) -> str:
    try:
        return json.loads(f'"{value}"')
    except ValueError:
        return value


async def _get(client: httpx.AsyncClient, url: str) -> httpx.Response:
    try:
        response = await client.get(url)
    except httpx.HTTPError as exc:
        raise ResolveError(f"連線 YouTube 失敗：{type(exc).__name__}", 502) from exc
    if response.status_code == 404:
        raise ResolveError("找不到這個頻道或影片", 404)
    if response.status_code != 200:
        raise ResolveError(f"YouTube 回應 HTTP {response.status_code}", 502)
    return response


async def _channel_url_from_video(client: httpx.AsyncClient, video_id: str) -> str:
    """影片 -> 頻道頁網址。先用官方 oEmbed，失敗再解析 watch 頁。"""
    watch_url = f"{YOUTUBE}/watch?v={video_id}"
    try:
        response = await client.get(
            f"{YOUTUBE}/oembed", params={"url": watch_url, "format": "json"}
        )
        if response.status_code == 200:
            kind, value = classify_input(response.json().get("author_url", ""))
            if kind == "path":
                return f"{YOUTUBE}{value}"
            if kind == "channel_id":
                return f"{YOUTUBE}/channel/{value}"
    except (httpx.HTTPError, ValueError, ResolveError):
        pass

    page = (await _get(client, watch_url)).text
    match = re.search(r'"videoDetails":\{.*?"channelId":"(UC[\w-]{22})"', page, re.S)
    if not match:
        raise ResolveError("無法從影片找到所屬頻道（影片可能為私人或已刪除）", 404)
    return f"{YOUTUBE}/channel/{match.group(1)}"


async def resolve_channel(raw: str) -> dict[str, str | None]:
    kind, value = classify_input(raw)
    async with httpx.AsyncClient(headers=HEADERS, timeout=15, follow_redirects=True) as client:
        if kind == "video":
            url = await _channel_url_from_video(client, value)
        elif kind == "channel_id":
            url = f"{YOUTUBE}/channel/{value}"
        else:
            url = f"{YOUTUBE}{value}"
        page = (await _get(client, url)).text

    channel_id, title, handle = parse_channel_page(page)
    return {"channel_id": channel_id, "title": title, "handle": handle}
