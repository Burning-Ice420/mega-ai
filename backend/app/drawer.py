from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont

from .detector import FaceDetection

try:
    _font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14
    )
except (OSError, IOError):
    _font = ImageFont.load_default()


def draw_bounding_box(
    image: Image.Image,
    detection: FaceDetection,
    color: str = "#00FF00",
    thickness: int = 3,
) -> Image.Image:
    canvas = image.copy()
    draw = ImageDraw.Draw(canvas)

    x, y, w, h = detection.x, detection.y, detection.width, detection.height

    draw.rectangle(
        [(x, y), (x + w, y + h)],
        outline=color,
        width=thickness,
    )

    label = f"{detection.confidence:.0%}"
    label_y = max(0, y - 18)
    draw.text((x, label_y), label, fill=color, font=_font)

    return canvas
