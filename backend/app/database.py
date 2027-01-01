"""SQLite 連線與 Session 管理。"""

import os
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _database_path() -> Path:
    configured = os.getenv("DATABASE_PATH")
    if not configured:
        return BACKEND_DIR.parent / "data" / "yt_shell.db"
    path = Path(configured)
    # 相對路徑一律以 backend/ 為基準，避免受啟動時的工作目錄影響
    return path if path.is_absolute() else (BACKEND_DIR / path).resolve()


DB_PATH = _database_path()

engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def _enable_foreign_keys(dbapi_connection, _record) -> None:
    # SQLite 預設不啟用外鍵，ON DELETE CASCADE 需要這行
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def init_db() -> None:
    from . import models  # noqa: F401  註冊資料表

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
