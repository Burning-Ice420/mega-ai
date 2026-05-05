from __future__ import annotations

latest_frame: bytes | None = None


def update_latest_frame(data: bytes) -> None:
    global latest_frame
    latest_frame = data


def get_latest_frame() -> bytes | None:
    return latest_frame
