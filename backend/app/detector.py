from __future__ import annotations

from dataclasses import dataclass

import mediapipe as mp
import numpy as np


@dataclass(frozen=True)
class FaceDetection:
    x: int
    y: int
    width: int
    height: int
    confidence: float
    frame_width: int
    frame_height: int


def denormalize_bbox(
    xmin: float,
    ymin: float,
    w_norm: float,
    h_norm: float,
    img_w: int,
    img_h: int,
) -> tuple[int, int, int, int]:
    x = max(0, int(xmin * img_w))
    y = max(0, int(ymin * img_h))
    w = min(int(w_norm * img_w), img_w - x)
    h = min(int(h_norm * img_h), img_h - y)
    return x, y, w, h


class FaceDetector:
    def __init__(self, min_confidence: float = 0.5) -> None:
        self._detector = mp.solutions.face_detection.FaceDetection(
            model_selection=0,
            min_detection_confidence=min_confidence,
        )

    def detect(self, image_array: np.ndarray) -> FaceDetection | None:
        h, w, _ = image_array.shape
        results = self._detector.process(image_array)

        if not results.detections:
            return None

        det = results.detections[0]
        bbox = det.location_data.relative_bounding_box
        confidence = det.score[0]

        px_x, px_y, px_w, px_h = denormalize_bbox(
            bbox.xmin, bbox.ymin, bbox.width, bbox.height, w, h
        )

        return FaceDetection(
            x=px_x,
            y=px_y,
            width=px_w,
            height=px_h,
            confidence=float(confidence),
            frame_width=w,
            frame_height=h,
        )

    def close(self) -> None:
        self._detector.close()
