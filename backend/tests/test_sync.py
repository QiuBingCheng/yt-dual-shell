"""同步流程：RSS、網頁備援、Shorts 偵測與失敗處理。"""

from app.services.page_fallback import parse_videos_tab

from .conftest import videos_tab

A = "UC" + "a" * 22
B = "UC" + "b" * 22
V1, V2, V3 = "video000001", "video000002", "video000003"


def add_channel(client, channel_id=A):
    response = client.post(
        "/api/channels", json={"channel_id": channel_id, "title": "頻道", "mode": "learning"}
    )
    assert response.status_code == 201
    return response.json()


def all_videos(client):
    for channel in client.get("/api/channels").json():
        client.patch(f"/api/channels/{channel['id']}", json={"filter_shorts": False})
    return {v["id"]: v for v in client.get("/api/videos?hide_shorts=false").json()}


def test_rss_sync_saves_videos_and_marks_shorts(client, youtube):
    youtube.feeds[A] = [V1, V2]
    youtube.shorts = {V2}

    assert add_channel(client)["sync"] == {
        "channel_id": A, "title": "頻道", "new_videos": 2, "error": None
    }
    videos = all_videos(client)
    assert videos[V1]["is_short"] is False
    assert videos[V2]["is_short"] is True


def test_resync_adds_only_new_videos_and_keeps_state(client, youtube):
    youtube.feeds[A] = [V1]
    add_channel(client)
    client.patch(f"/api/videos/{V1}", json={"is_watched": True, "is_saved": True})

    youtube.feeds[A] = [V1, V2]
    assert client.post("/api/sync").json()["new_videos"] == 1

    videos = all_videos(client)
    assert set(videos) == {V1, V2}
    assert videos[V1]["is_watched"] and videos[V1]["is_saved"]


def test_falls_back_to_web_page_when_rss_fails(client, youtube):
    youtube.pages[A] = [V1, V2]

    assert add_channel(client)["sync"]["new_videos"] == 2
    # -08:00 要換算成 UTC
    assert all_videos(client)[V1]["published_at"] == "2026-12-01T16:00:00+00:00"


def test_fallback_only_reads_watch_page_for_new_videos(client, youtube):
    youtube.pages[A] = [V1]
    add_channel(client)

    youtube.pages[A] = [V2, V1]
    youtube.requests.clear()
    assert client.post("/api/sync").json()["new_videos"] == 1

    watched = [r for r in youtube.requests if "/watch?" in r]
    assert len(watched) == 1 and V2 in watched[0]


def test_both_sources_failing_reports_error_without_breaking_others(client, youtube):
    youtube.feeds[B] = [V3]
    add_channel(client, A)  # A 的 RSS 和網頁都是 503
    add_channel(client, B)

    results = {r["channel_id"]: r for r in client.post("/api/sync").json()["channels"]}
    assert "備援也失敗" in results[A]["error"]
    assert results[B]["error"] is None
    channels = {c["id"]: c for c in client.get("/api/channels").json()}
    assert channels[A]["last_synced_at"] is None


def test_videos_tab_ignores_non_videos_page():
    # 沒有影片分頁的頻道會被導到首頁，首頁可能混有別人的影片
    assert parse_videos_tab(videos_tab([V1], url="/@someone/featured")) == []
