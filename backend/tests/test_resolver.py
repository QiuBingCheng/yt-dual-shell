"""使用者輸入解析：功能正確，而且不會被用來抓任意網址。"""

import pytest

from app.services.resolver import ResolveError, classify_input

CHANNEL_ID = "UC" + "a" * 22


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (CHANNEL_ID, ("channel_id", CHANNEL_ID)),
        (f"https://www.youtube.com/channel/{CHANNEL_ID}", ("channel_id", CHANNEL_ID)),
        ("@3blue1brown", ("path", "/@3blue1brown")),
        ("youtube.com/@veritasium/videos", ("path", "/@veritasium")),
        ("https://www.youtube.com/watch?v=aircAruvnKk&t=10", ("video", "aircAruvnKk")),
        ("https://youtu.be/aircAruvnKk", ("video", "aircAruvnKk")),
        ("https://m.youtube.com/shorts/aircAruvnKk", ("video", "aircAruvnKk")),
    ],
)
def test_supported_inputs(raw, expected):
    assert classify_input(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "https://evil.example/@someone",
        "https://youtube.com.evil.example/@someone",
        "https://www.youtube.com@evil.example/@someone",
        "http://127.0.0.1:8000/docs",
        "file:///etc/passwd",
        "@../../etc",
        "https://www.youtube.com/watch?v=short",
        "https://www.youtube.com/",
    ],
)
def test_rejected_inputs(raw):
    with pytest.raises(ResolveError):
        classify_input(raw)
