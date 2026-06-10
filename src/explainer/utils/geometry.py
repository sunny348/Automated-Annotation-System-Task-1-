"""2-D bounding-box and image-fitting geometry helpers.

Previously these were private methods on ``stages/render.py::Renderer`` and a
private function in ``stages/layout.py``.  Extracting them here makes them
individually testable and available to any module that needs coordinate maths.

All functions are pure (no side-effects, no global state).

Import rule: stdlib + Pillow only.  No numpy, no cv2, no heavy deps.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from PIL import Image

# (x1, y1, x2, y2) in pixel coordinates — top-left origin, x grows right.
Box = Tuple[int, int, int, int]


def union_boxes(boxes: List[Box]) -> Box:
    """Return the smallest box that contains all *boxes*.

    Raises ``ValueError`` if *boxes* is empty.
    """
    if not boxes:
        raise ValueError("union_boxes() requires at least one box")
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def scale_box(box: Box, scale: float, offset: Tuple[int, int]) -> Box:
    """Transform *box* from source-image coordinates to canvas coordinates.

    Used by the renderer to map slide-pixel boxes (as detected by OCR) to
    the output canvas after the slide has been scaled and centred.

    Args:
        box:    ``(x1, y1, x2, y2)`` in source-image pixels.
        scale:  Uniform scale factor applied to the slide image.
        offset: ``(ox, oy)`` paste offset of the scaled slide on the canvas.

    Returns:
        ``(x1, y1, x2, y2)`` in canvas pixels.
    """
    ox, oy = offset
    return (
        int(box[0] * scale + ox),
        int(box[1] * scale + oy),
        int(box[2] * scale + ox),
        int(box[3] * scale + oy),
    )


def fit_image(
    image: Image.Image,
    target_w: int,
    target_h: int,
    bg: Tuple[int, int, int] = (255, 255, 255),
) -> Tuple[Image.Image, float, Tuple[int, int]]:
    """Scale *image* to fit inside ``target_w × target_h``, centred on white.

    The image is scaled uniformly (no distortion); the remaining space is
    filled with *bg*.

    Returns:
        ``(canvas, scale, offset)`` where:
        - *canvas*: a new ``RGB`` image of size ``(target_w, target_h)``
        - *scale*:  uniform scale factor applied to the original image
        - *offset*: ``(left, top)`` paste position of the scaled image
    """
    ow, oh = image.size
    scale = min(target_w / ow, target_h / oh)
    new_w, new_h = int(ow * scale), int(oh * scale)
    scaled = image.resize((new_w, new_h), Image.LANCZOS)
    canvas = Image.new("RGB", (target_w, target_h), bg)
    offset = ((target_w - new_w) // 2, (target_h - new_h) // 2)
    canvas.paste(scaled, offset)
    return canvas, scale, offset
