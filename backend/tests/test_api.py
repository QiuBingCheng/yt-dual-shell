"""影片篩選、刪除連鎖與 Host 防護。"""

from datetime import datetime

import pytest
from sqlmodel import Session, select

from app.database import engine
from app.models import Channel, Video, VideoSummary

A = "UC" + "a" * 22
B = "UC" + "b" * 22


@pytest.fixture
def data():
    """A：學習、過濾 Shorts。B：娛樂、不過濾。"""
    with Session(engine) as session:
        session.add(Channel(id=A, title="A", mode="learning"))
        session.add(Channel(id=B, title="B", mode="entertainment", filter_shorts=False))
        session.commit()
        for day, (video_id, channel_id, extra) in enumerate(
            [
                ("a_long", A, {}),
                ("a_short", A, {"is_short": True}),
                ("a_watched", A, {"is_watched": True}),
                ("a_saved", A, {"is_saved": True}),
                ("b_long", B, {}),
                ("b_short", B, {"is_short": True}),
            ],
            start=1,
        ):
            session.add(
                Video(
                    id=video_id,
                    channel_id=channel_id,
                    title=video_id,
                    thumbnail_url="x",
                    published_at=datetime(2026, 12, day),
                    **extra,
                )
            )
        session.commit()


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        # 由新到舊排序
        ("mode=learning", ["a_saved", "a_watched", "a_long"]),
        ("mode=learning&watched=false", ["a_saved", "a_long"]),
        ("mode=learning&saved_only=true", ["a_saved"]),
        # 全域開關關閉時，仍尊重頻道的 filter_shorts
        ("mode=learning&hide_shorts=false", ["a_saved", "a_watched", "a_long"]),
        ("mode=entertainment&hide_shorts=false", ["b_short", "b_long"]),
        ("mode=entertainment", ["b_long"]),
    ],
)
def test_video_filters(client, data, query, expected):
    assert [v["id"] for v in client.get(f"/api/videos?{query}").json()] == expected


def test_deleting_channel_removes_only_its_videos_and_summaries(client, data):
    with Session(engine) as session:
        session.add(VideoSummary(video_id="a_long"))
        session.commit()

    assert client.delete(f"/api/channels/{A}").status_code == 204

    with Session(engine) as session:
        assert {v.channel_id for v in session.exec(select(Video))} == {B}
        assert session.exec(select(VideoSummary)).all() == []


def test_unknown_host_is_rejected(client):
    assert client.get("/api/channels", headers={"Host": "evil.example"}).status_code == 400
