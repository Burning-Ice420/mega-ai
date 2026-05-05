from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import close_db, init_db
from .roi import router as roi_router
from .video import router as video_router
from .ws import router as ws_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(
    title="FaceFrame",
    description="Real-time face detection streaming system",
    version="1.0.0",
    docs_url=settings.DOCS_URL,
    redoc_url=settings.DOCS_URL and "/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ws_router)
app.include_router(video_router)
app.include_router(roi_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.on_event("startup")
async def startup():
    logger.info("Starting FaceFrame server...")
    await init_db()
    logger.info("FaceFrame server ready.")


@app.on_event("shutdown")
async def shutdown():
    logger.info("Shutting down FaceFrame server...")
    await close_db()
    logger.info("FaceFrame server stopped.")
