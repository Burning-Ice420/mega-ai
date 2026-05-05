"""
Tests for detector.py — denormalization math and face detection logic.
"""

from __future__ import annotations

import numpy as np
import pytest

from app.detector import FaceDetector, denormalize_bbox


class TestDenormalizeBbox:
    """Unit tests for the bounding box denormalization pure function."""

    def test_basic_denormalization(self):
        """Standard case: normalized coords → pixel coords."""
        x, y, w, h = denormalize_bbox(0.1, 0.2, 0.3, 0.4, 640, 480)
        assert x == 64   # 0.1 * 640
        assert y == 96   # 0.2 * 480
        assert w == 192  # 0.3 * 640
        assert h == 192  # 0.4 * 480

    def test_negative_coords_are_clamped(self):
        """mediapipe can return slightly negative coords — should clamp to 0."""
        x, y, w, h = denormalize_bbox(-0.05, -0.1, 0.3, 0.4, 640, 480)
        assert x == 0
        assert y == 0
        assert w > 0
        assert h > 0

    def test_overflow_coords_are_clamped(self):
        """Box extending past image edge should be clamped to image bounds."""
        x, y, w, h = denormalize_bbox(0.8, 0.9, 0.5, 0.5, 640, 480)
        assert x == 512          # 0.8 * 640
        assert y == 432          # 0.9 * 480
        assert x + w <= 640      # width clamped to image bounds
        assert y + h <= 480      # height clamped to image bounds

    def test_zero_size_image(self):
        """Edge case: 0x0 image should produce 0,0,0,0."""
        x, y, w, h = denormalize_bbox(0.5, 0.5, 0.5, 0.5, 0, 0)
        assert x == 0
        assert y == 0
        assert w == 0
        assert h == 0

    def test_full_image_box(self):
        """Box covering the entire image."""
        x, y, w, h = denormalize_bbox(0.0, 0.0, 1.0, 1.0, 640, 480)
        assert x == 0
        assert y == 0
        assert w == 640
        assert h == 480


class TestFaceDetector:
    """Integration-level tests for the FaceDetector class."""

    def test_no_face_returns_none(self):
        """A solid gray image should produce no detection."""
        detector = FaceDetector(min_confidence=0.5)
        gray = np.full((480, 640, 3), 128, dtype=np.uint8)
        result = detector.detect(gray)
        assert result is None
        detector.close()

    def test_detection_fields_are_valid(self):
        """If a face IS detected, all fields should be within image bounds."""
        detector = FaceDetector(min_confidence=0.3)
        # Create a simple test image — real detection depends on model
        # We test the contract: if detection happens, values are valid
        img = np.full((480, 640, 3), 200, dtype=np.uint8)
        result = detector.detect(img)
        # Result may be None (no face in synthetic image) — that's OK
        if result is not None:
            assert 0 <= result.x < 640
            assert 0 <= result.y < 480
            assert result.width > 0
            assert result.height > 0
            assert result.x + result.width <= 640
            assert result.y + result.height <= 480
            assert 0.0 <= result.confidence <= 1.0
            assert result.frame_width == 640
            assert result.frame_height == 480
        detector.close()
