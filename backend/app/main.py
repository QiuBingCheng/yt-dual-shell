"""FastAPI 入口。"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from .database import init_db
from .routers import channels, sync, videos


def _env_list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="YT Dual Shell API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_env_list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
# API 沒有登入機制，只接受本機 Host 以防 DNS rebinding
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=_env_list("ALLOWED_HOSTS", "localhost,127.0.0.1"),
)

app.include_router(channels.router)
app.include_router(videos.router)
app.include_router(sync.router)
