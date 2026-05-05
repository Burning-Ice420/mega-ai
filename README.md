# FaceFrame

Real-time face detection streaming system. Browser webcam → WebSocket → Python face detection (mediapipe) → Pillow bounding box drawing → PostgreSQL persistence → annotated stream back to browser.

**No OpenCV.** Detection uses `mediapipe.solutions.face_detection`, drawing uses `PIL.ImageDraw`.

---

## Architecture

```
┌─────────────┐    WebSocket     ┌─────────────┐    asyncpg    ┌──────────────┐
│   Browser    │ ◄──────────────►│   FastAPI    │ ◄────────────►│  PostgreSQL   │
│   (React)    │  JPEG frames    │  (Python)    │  ROI events   │  (Docker)     │
│   :3000      │                 │  :8000       │               │  :5432        │
└─────────────┘                  └─────────────┘               └──────────────┘
```

### Frame Pipeline

```
Webcam → Canvas → JPEG blob → WebSocket → Pillow decode → mediapipe detect
→ Pillow draw rectangle → JPEG encode → WebSocket → Browser <img>
                                    ↓
                          asyncio.create_task → PostgreSQL (roi_events)
```

---

## Quick Start

```bash
# 1. Clone and configure
git clone <repo-url> && cd faceframe
cp .env.example .env

# 2. Build and run (one command)
docker-compose up --build

# 3. Open browser
# http://localhost:3000
```

That's it. Allow webcam access when prompted. A green bounding box will appear around detected faces in real-time.

---

## API Endpoints

| Endpoint | Protocol | Description |
|---|---|---|
| `WS /ws/stream` | WebSocket | Send raw JPEG frames, receive annotated JPEG frames |
| `GET /video/feed` | HTTP | MJPEG stream (use with `<img src="...">`) |
| `GET /roi/data` | HTTP | Paginated JSON of saved ROI records |
| `GET /health` | HTTP | Health check (used by Docker) |

### `GET /roi/data` Parameters

| Param | Type | Default | Description |
|---|---|---|---|
| `limit` | int | 20 | Records per page (1-100) |
| `offset` | int | 0 | Records to skip |
| `session_id` | UUID | null | Filter by session |

---

## Project Structure

```
├── docker-compose.yml          # Three-service orchestration
├── .env.example                # Environment variables template
├── backend/
│   ├── Dockerfile              # python:3.11-slim + mediapipe deps
│   ├── entrypoint.sh           # Alembic migrations → uvicorn
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── app/
│   │   ├── main.py             # FastAPI app, routers, lifecycle
│   │   ├── config.py           # Environment-based settings
│   │   ├── db.py               # Async SQLAlchemy engine
│   │   ├── models.py           # sessions + roi_events tables
│   │   ├── detector.py         # mediapipe face detection wrapper
│   │   ├── drawer.py           # Pillow bounding box drawing
│   │   ├── frame_buffer.py     # Shared MJPEG frame buffer
│   │   ├── ws.py               # WebSocket handler + pipeline
│   │   ├── video.py            # MJPEG streaming endpoint
│   │   └── roi.py              # ROI query endpoint
│   ├── migrations/             # Alembic migrations
│   └── tests/                  # pytest test suite
└── frontend/
    ├── Dockerfile              # Multi-stage Node → nginx
    ├── nginx.conf              # Reverse proxy with WS support
    └── src/
        ├── App.jsx             # Root layout
        ├── index.css           # Design system
        └── components/
            ├── VideoFeed.jsx   # Webcam capture + WS streaming
            ├── RoiTable.jsx    # Auto-refreshing detection table
            └── StatusBar.jsx   # Connection + FPS indicators
```

---

## Design Decisions

- **No OpenCV** — `mediapipe` for detection, `PIL.ImageDraw` for drawing, `PIL.Image` for codec
- **`model_selection=0`** — short-range model optimised for webcam (faces < 2m)
- **Copy, don't mutate** — `drawer.py` always works on a copy of the input image
- **Coordinate clamping** — mediapipe can return slightly negative normalised coords; we clamp to image bounds
- **Fire-and-forget DB writes** — `asyncio.create_task` prevents DB latency from blocking the video stream
- **`--workers 1`** — frame buffer uses module-level state, intentionally single-process (documented limitation)
- **No over-engineering** — no Redis, no Celery, no WebRTC, no JWT, no Kubernetes

---

## Verification

```bash
# Confirm no OpenCV anywhere
grep -r "import cv2" backend/
# Should return zero results

# Run tests (requires running DB or skip integration tests)
cd backend && pytest tests/ -v

# Manual browser test
# 1. Open http://localhost:3000
# 2. Click "Start Detection"
# 3. Green box should appear on face within 3 seconds
# 4. ROI table should update in real-time
# 5. http://localhost:8000/video/feed should show MJPEG stream
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite 5 |
| Backend | FastAPI, uvicorn |
| Detection | mediapipe (Python, no OpenCV) |
| Drawing | Pillow (PIL) |
| Database | PostgreSQL 15, SQLAlchemy (async), asyncpg |
| Migrations | Alembic |
| Infrastructure | Docker, Docker Compose |
| Testing | pytest, httpx, pytest-asyncio |
