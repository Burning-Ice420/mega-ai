"""
Shared test fixtures.
"""

from __future__ import annotations

import io

import pytest
from PIL import Image


@pytest.fixture
def sample_jpeg_bytes() -> bytes:
    """Generate a simple 640x480 JPEG image with a solid color (no face)."""
    img = Image.new("RGB", (640, 480), color=(128, 128, 128))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@pytest.fixture
def sample_image() -> Image.Image:
    """Generate a simple 640x480 RGB PIL Image."""
    return Image.new("RGB", (640, 480), color=(128, 128, 128))
