#!/bin/bash
set -e

echo "========================================="
echo "  FaceFrame Backend — Starting Up"
echo "========================================="

echo "[1/2] Running database migrations..."
alembic upgrade head
echo "       Migrations complete."

echo "[2/2] Starting uvicorn server..."
if [ "$ENV" = "development" ]; then
    echo "       Mode: DEVELOPMENT (hot-reload enabled)"
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
else
    echo "       Mode: PRODUCTION (single worker)"
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
fi
