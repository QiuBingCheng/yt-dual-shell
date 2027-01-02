"""背景同步工作與進度。

狀態只存在記憶體裡：後端重啟後進度歸零，且只適用單一 process。
"""

import asyncio
import logging

from sqlmodel import Session

from ..database import engine
from ..models import Channel
from ..schemas import SyncStatus
from .rss_sync import sync_channels

logger = logging.getLogger(__name__)

_status = SyncStatus()
_task: asyncio.Task | None = None  # 保留參照，避免執行中的 task 被回收


def get_status() -> SyncStatus:
    return _status


def start(channel_ids: list[str]) -> SyncStatus:
    """啟動背景同步；已有工作在跑時，直接回傳它的進度。"""
    global _status, _task
    if not _status.running:
        _status = SyncStatus(running=bool(channel_ids), total=len(channel_ids))
        if channel_ids:
            _task = asyncio.create_task(_run(_status, channel_ids))
    return _status


async def _run(status: SyncStatus, channel_ids: list[str]) -> None:
    try:
        with Session(engine) as session:
            for channel_id in channel_ids:
                channel = session.get(Channel, channel_id)
                status.current = channel.title if channel else None
                # 一次一個頻道：鎖會在頻道之間釋放，同步中仍可新增頻道
                for result in await sync_channels(session, [channel_id]):
                    status.channels.append(result)
                    status.new_videos += result.new_videos
                status.done += 1
    except Exception:
        logger.exception("背景同步中斷")
    finally:
        status.running = False
        status.current = None
