# FaceFrame — Technical Documentation

## Table of Contents
1. [System Overview](#system-overview)
2. [Architecture](#architecture)
3. [Frame Pipeline](#frame-pipeline)
4. [Performance Optimizations](#performance-optimizations)
5. [Backend Modules](#backend-modules)
6. [Frontend Components](#frontend-components)
7. [Database Schema](#database-schema)
8. [Infrastructure](#infrastructure)
9. [API Reference](#api-reference)
10. [Design Decisions](#design-decisions)
11. [Known Limitations](#known-limitations)

---

## System Overview

FaceFrame is a real-time face detection streaming system. The browser captures webcam frames, sends them over WebSocket to a Python backend, which detects faces using mediapipe, draws bounding boxes using Pillow, persists coordinates to PostgreSQL, and streams annotated frames back.

**Hard constraint: no OpenCV.** Detection uses `mediapipe.solutions.face_detection`, image manipulation uses `PIL` (Pillow).

---

## Architecture

```
Browser (React :3000) <--WebSocket--> FastAPI (:8000) <--asyncpg--> PostgreSQL (:5432)
                                         |
                            nginx reverse proxy at :3000
                          (WS upgrade + MJPEG + REST proxy)
```

Three Docker containers via `docker-compose.yml`:
- **db**: PostgreSQL 15 Alpine, persistent volume, healthcheck via `pg_isready`
- **backend**: Python 3.11 slim + mediapipe + Pillow + FastAPI
- **frontend**: Vite React build served via nginx 1.25

---

## Frame Pipeline

```
Browser                          Server                         Database
getUserMedia → canvas.toBlob     receive_bytes()
  (JPEG q=0.55)                    │
       │                           ▼
  WebSocket binary            validate size < 2MB
       │                           │
       │                           ▼ [thread pool]
       │                    Pillow decode → RGB
       │                           │
       │                    ┌──────┴───────┐
       │                    │every 3rd     │skip frames
       │                    │frame         │
       │                    ▼              ▼
       │               mediapipe      use cached
       │               .process()     detection
       │                    │              │
       │                    ▼              │
       │               update cache        │
       │                    └──────┬───────┘
       │                           │
       │                    draw_bounding_box()
       │                    (on image.copy())
       │                           │
       │                    JPEG encode (q=70)
       │                           │
  ◄─── send_bytes() ──────────────┘
       │                           ├──► frame_buffer (MJPEG)
  createObjectURL()                └──► asyncio.create_task → INSERT roi_events
       │
  display <img>
       │
  revokeObjectURL(prev)
       │
  sendFrame() → loop
```

---

## Performance Optimizations

### 1. Pipelined Ping-Pong (Frontend)
Pipeline depth 2: up to 2 frames in flight simultaneously. On `ws.onopen` send 2 frames. On each `ws.onmessage` display result and send 1 more. `inFlightRef` decrements on ALL messages (not just Blobs) to prevent deadlock from JSON errors.

### 2. Frame Skipping with Cached Detection (Backend)
`DETECT_INTERVAL = 3` — mediapipe runs every 3rd frame (~35ms). Skip frames reuse cached detection to draw the same bbox (~8ms). Average drops from ~50ms to ~20ms per frame.

### 3. Thread Pool Offloading (Backend)
All CPU work runs in `run_in_executor()`. mediapipe's C extensions release the GIL, providing real parallelism.

### 4. Skip Re-encode on No Detection
When no face exists and no cached bbox, original JPEG bytes are returned directly.

### 5. Lower Resolution and JPEG Quality
Webcam: 480x360. Client JPEG: 0.55. Server re-encode: 70.

---

## Backend Modules

### config.py
Reads env vars via `os.getenv` with defaults. `@lru_cache` singleton. Controls DATABASE_URL, CORS_ORIGINS, MAX_FRAME_SIZE (2MB), ENV, DOCS_URL.

### db.py
Async SQLAlchemy engine with asyncpg. Pool 5 + overflow 10. `init_db()` runs SELECT 1 at startup. `close_db()` disposes pool. `get_db()` is a FastAPI dependency.

### models.py
Two SQLAlchemy Core tables. `sessions`: UUID PK, started_at, ended_at, client_ip. `roi_events`: UUID PK, FK to sessions (CASCADE), captured_at (indexed), x/y/width/height/confidence/frame dimensions.

### detector.py
Wraps `mediapipe.solutions.face_detection.FaceDetection`. `model_selection=0` (short-range, webcam < 2m). `denormalize_bbox()` clamps mediapipe's potentially out-of-bounds normalized coords to pixel values. Returns frozen `FaceDetection` dataclass. Single-face only.

### drawer.py
PIL ImageDraw on `image.copy()` (never mutates original). Pre-loads DejaVuSans-Bold 14pt at module level. Draws green rectangle + confidence label.

### frame_buffer.py
Module-level `latest_frame: bytes | None`. Written by WS handler, read by MJPEG endpoint. Only safe with `--workers 1`.

### ws.py
WebSocket handler. Per-connection: create session → detection loop → close session. Frame skipping via `frame_count % DETECT_INTERVAL`. CPU work in thread pool. DB writes fire-and-forget via `asyncio.create_task`.

### video.py
MJPEG at `GET /video/feed`. Async generator yields multipart frames from shared buffer at ~30fps.

### roi.py
`GET /roi/data` with limit/offset pagination, optional session_id filter. Returns total + events array sorted by captured_at DESC.

### main.py
FastAPI app. Mounts 3 routers, CORS, `/health` endpoint, startup/shutdown lifecycle.

---

## Frontend Components

### App.jsx
Root. Holds wsStatus, fps, sessionStart, detectionCount state. Renders header + main (VideoFeed + RoiTable) + StatusBar.

### VideoFeed.jsx
Webcam + WebSocket streaming. Refs: videoRef (hidden video), canvasRef (frame extraction), wsRef, inFlightRef (max 2). `sendFrame()`: canvas → toBlob → ws.send. Called 2x on open, 1x per response. Revokes previous ObjectURL to prevent memory leak.

### RoiTable.jsx
Polls `/roi/data?limit=20&offset=0` every 2s. Table with Time/X/Y/W/H/Conf. Loading/error/empty states. Top 3 rows get entrance animation.

### StatusBar.jsx
Connection dot (green pulse), FPS counter, frame count, session timer (MM:SS).

---

## Database Schema

```sql
CREATE TABLE sessions (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    started_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at    TIMESTAMPTZ,
    client_ip   VARCHAR
);

CREATE TABLE roi_events (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id   UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    captured_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    x            INT NOT NULL,
    y            INT NOT NULL,
    width        INT NOT NULL,
    height       INT NOT NULL,
    confidence   FLOAT NOT NULL,
    frame_width  INT NOT NULL,
    frame_height INT NOT NULL
);

CREATE INDEX ON roi_events(session_id);
CREATE INDEX ON roi_events(captured_at);
```

---

## Infrastructure

### Backend Dockerfile
python:3.11-slim (Trixie). System deps: libgl1, libglx-mesa0, libglib2.0-0, curl, fonts-dejavu-core. `ENV PYTHONPATH=/app` for Alembic. HEALTHCHECK via curl.

### Frontend Dockerfile
Multi-stage: Node 20 build → nginx 1.25 serve.

### nginx.conf
Port 3000. SPA fallback. `/ws/` proxy with Upgrade+Connection headers (86400s timeout). `/video/` proxy unbuffered for MJPEG. `/roi/` and `/health` REST proxy.

### entrypoint.sh
`alembic upgrade head` → `exec uvicorn`. Dev: `--reload`. Prod: `--workers 1`. Uses `exec` for PID 1 signal handling.

---

## API Reference

| Endpoint | Method | Description |
|---|---|---|
| `/ws/stream` | WebSocket | Send JPEG → receive annotated JPEG |
| `/video/feed` | GET | MJPEG stream |
| `/roi/data` | GET | Paginated ROI JSON |
| `/health` | GET | `{"status": "ok"}` |

### GET /roi/data params
- `limit` (int, 1-100, default 20)
- `offset` (int, >= 0, default 0)
- `session_id` (UUID, optional)

---

## Design Decisions

| Decision | Why |
|---|---|
| No OpenCV | PRD constraint |
| model_selection=0 | Short-range, faster for webcam < 2m |
| image.copy() in drawer | ImageDraw mutates originals |
| Coordinate clamping | mediapipe returns out-of-bounds values |
| asyncio.create_task for DB | DB latency must never block video |
| --workers 1 | frame_buffer is module-level state |
| Pipeline depth 2 | Depth 3 caused deadlocks |
| DETECT_INTERVAL = 3 | Balance FPS vs detection freshness |
| PYTHONPATH=/app | Alembic can't resolve app package without it |

---

## Known Limitations

1. Single-worker only (frame_buffer is module state)
2. Single-face only (first mediapipe detection used)
3. No auth (no JWT, no cookies)
4. CPU-only detection (GPU needs TensorRT/ONNX)
5. No horizontal scaling (single WS, single process)

---

## Quick Start

```bash
cp .env.example .env
docker-compose up --build
# http://localhost:3000
```
