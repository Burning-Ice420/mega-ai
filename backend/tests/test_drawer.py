"""
Tests for drawer.py — Pillow bounding box drawing.
"""

from __future__ import annotations

import io

from PIL import Image

from app.detector import FaceDetection
from app.drawer import draw_bounding_box


class TestDrawBoundingBox:
    """Unit tests for the Pillow drawing module."""

    def _make_detection(
        self, x=100, y=100, width=200, height=200, confidence=0.95
    ) -> FaceDetection:
        return FaceDetection(
            x=x, y=y, width=width, height=height,
            confidence=confidence, frame_width=640, frame_height=480,
        )

    def test_returns_valid_jpeg(self, sample_image):
        """Drawing a box should produce a valid JPEG when re-encoded."""
        detection = self._make_detection()
        result = draw_bounding_box(sample_image, detection)

        # Verify it's a PIL Image
        assert isinstance(result, Image.Image)

        # Verify it encodes to valid JPEG
        buf = io.BytesIO()
        result.save(buf, format="JPEG")
        buf.seek(0)
        reloaded = Image.open(buf)
        assert reloaded.size == (640, 480)

    def test_does_not_mutate_original(self, sample_image):
        """The original image must NOT be modified — drawer works on a copy."""
        detection = self._make_detection()

        # Get a pixel value from the original before drawing
        original_pixel = sample_image.getpixel((150, 150))

        _ = draw_bounding_box(sample_image, detection)

        # Original should be unchanged
        assert sample_image.getpixel((150, 150)) == original_pixel

    def test_rectangle_pixels_are_green(self, sample_image):
        """The drawn rectangle should have green pixels on the border."""
        detection = self._make_detection(x=100, y=100, width=200, height=200)
        result = draw_bounding_box(sample_image, detection, color="#00FF00", thickness=3)

        # Check a pixel on the top edge of the box (should be green)
        # The middle of the top edge
        pixel = result.getpixel((200, 100))  # x=200 is middle of the box top edge
        assert pixel[1] > 200  # green channel should be high
        assert pixel[0] < 50   # red channel should be low
        assert pixel[2] < 50   # blue channel should be low

    def test_box_at_image_edge(self):
        """Drawing a box at (0,0) should not crash."""
        image = Image.new("RGB", (640, 480), color=(128, 128, 128))
        detection = self._make_detection(x=0, y=0, width=50, height=50)
        result = draw_bounding_box(image, detection)
        assert result.size == (640, 480)

    def test_confidence_label_visible(self, sample_image):
        """The confidence label should modify pixels above the box."""
        detection = self._make_detection(x=100, y=30, confidence=0.99)
        result = draw_bounding_box(sample_image, detection, color="#00FF00")

        # Check that the area above the box (where the label goes) has been drawn on
        # At y=12 (label area), pixels should differ from the original gray
        label_pixel = result.getpixel((105, 15))
        gray_pixel = sample_image.getpixel((105, 15))
        # At least one channel should differ if text was drawn
        assert label_pixel != gray_pixel
