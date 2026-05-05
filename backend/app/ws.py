from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from io import BytesIO

import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from PIL import Image
from sqlalchemy import insert, update

from .config import get_settings
from .db import AsyncSessionLocal
from .detector import FaceDetection, FaceDetector
from .drawer import draw_bounding_box
from .frame_buffer import update_latest_frame
from .models import roi_events, sessions

logger = logging.getLogger(__name__)
router = APIRouter()

settings = get_settings()

DETECT_INTERVAL = 3


async def _create_session(client_ip: str) -> uuid.UUID:
    session_id = uuid.uuid4()
    async with AsyncSessionLocal() as db:
        await db.execute(
            insert(sessions).values(
                id=session_id,
                client_ip=client_ip,
            )
        )
        await db.commit()
    logger.info(f"Session created: {session_id} from {client_ip}")
    return session_id


async def _close_session(session_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(
            update(sessions)
            .where(sessions.c.id == session_id)
            .values(ended_at=datetime.now(timezone.utc))
        )
        await db.commit()
    logger.info(f"Session closed: {session_id}")


async def _save_roi(session_id: uuid.UUID, detection: FaceDetection) -> None:
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(
                insert(roi_events).values(
                    id=uuid.uuid4(),
                    session_id=session_id,
                    captured_at=datetime.now(timezone.utc),
                    x=detection.x,
                    y=detection.y,
                    width=detection.width,
                    height=detection.height,
                    confidence=detection.confidence,
                    frame_width=detection.frame_width,
                    frame_height=detection.frame_height,
                )
            )
            await db.commit()
    except Exception as e:
        logger.error(f"Failed to save ROI: {e}")


def _process_frame_sync(
    data: bytes,
    detector: FaceDetector,
    cached_detection: FaceDetection | None,
    run_detection: bool,
) -> tuple[bytes, FaceDetection | None, bool]:
    try:
        image = Image.open(BytesIO(data)).convert("RGB")
    except Exception:
        return None, None, False

    if run_detection:
        np_array = np.array(image)
        detection = detector.detect(np_array)

        if detection is not None:
            annotated = draw_bounding_box(image, detection)
            buf = BytesIO()
            annotated.save(buf, format="JPEG", quality=70)
            return buf.getvalue(), detection, True
        else:
            return data, None, True
    else:
        if cached_detection is not None:
            annotated = draw_bounding_box(image, cached_detection)
            buf = BytesIO()
            annotated.save(buf, format="JPEG", quality=70)
            return buf.getvalue(), cached_detection, False
        else:
            return data, None, False


@router.websocket("/ws/stream")
async def stream(websocket: WebSocket) -> None:
    client_ip = "unknown"
    if websocket.client:
        client_ip = websocket.client.host

    session_id = await _create_session(client_ip)
    detector = FaceDetector()
    loop = asyncio.get_event_loop()

    frame_count = 0
    cached_detection: FaceDetection | None = None

    await websocket.accept()
    logger.info(f"WebSocket connected: {session_id}")

    try:
        while True:
            data = await websocket.receive_bytes()

            if len(data) > settings.MAX_FRAME_SIZE:
                await websocket.send_json({"error": "frame_too_large"})
                continue

            run_detection = (frame_count % DETECT_INTERVAL == 0)
            frame_count += 1

            frame_bytes, detection, is_new = await loop.run_in_executor(
                None,
                _process_frame_sync,
                data,
                detector,
                cached_detection,
                run_detection,
            )

            if frame_bytes is None:
                await websocket.send_json({"error": "invalid_frame"})
                continue

            if is_new:
                cached_detection = detection

            if is_new and detection is not None:
                asyncio.create_task(_save_roi(session_id, detection))

            update_latest_frame(frame_bytes)

            await websocket.send_bytes(frame_bytes)

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        await _close_session(session_id)
        detector.close()
        logger.info(f"Cleaned up session: {session_id}")
