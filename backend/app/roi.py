from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models import roi_events

router = APIRouter()


@router.get("/roi/data")
async def get_roi_data(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session_id: UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    query = select(roi_events).order_by(roi_events.c.captured_at.desc())
    count_query = select(func.count()).select_from(roi_events)

    if session_id is not None:
        query = query.where(roi_events.c.session_id == session_id)
        count_query = count_query.where(roi_events.c.session_id == session_id)

    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    query = query.limit(limit).offset(offset)
    result = await db.execute(query)
    rows = result.fetchall()

    events = []
    for row in rows:
        events.append(
            {
                "id": str(row.id),
                "session_id": str(row.session_id),
                "captured_at": row.captured_at.isoformat(),
                "x": row.x,
                "y": row.y,
                "width": row.width,
                "height": row.height,
                "confidence": round(row.confidence, 4),
                "frame_width": row.frame_width,
                "frame_height": row.frame_height,
            }
        )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "events": events,
    }
