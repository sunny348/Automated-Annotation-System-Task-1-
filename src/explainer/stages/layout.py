"""Stage 3b — Locate the question box, option boxes, and write area on the slide.

Highlights need pixel boxes for the question and each option; the handwriting
needs a large empty rectangle to write into.  This module finds them via OCR
(easyocr) and simple geometric grouping, then merges in any manual overrides
from ``solution.json``.

All coordinates are in *original* slide pixels.  The renderer scales them to
the output canvas using the slide→canvas transform it computes at render time.

OCR results are cached to ``<slide>.ocr.json`` so detection runs only once per
slide.  When all required regions are manually overridden in ``solution.json``,
easyocr is never imported — keeping the pipeline usable without a GPU.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..core.question import Box, RegionOverrides
from ..utils.cache import cache_path_for
from ..utils.geometry import union_boxes

# Matches option lines like "(A) 3 units" or "A) 3 units".
_OPTION_RE = re.compile(r"^\(?\s*([A-Da-d])\s*\)?\b")


@dataclass
class OcrBox:
    """One text detection result from easyocr."""

    text: str
    conf: float
    box: Box  # (x1, y1, x2, y2)


@dataclass
class Layout:
    """Resolved pixel regions for a single slide."""

    size: Tuple[int, int]               # (width, height) of the slide in px
    question: Optional[Box]
    options: Dict[str, Box] = field(default_factory=dict)
    write_area: Box = (0, 0, 0, 0)


# ---------------------------------------------------------------------------
# OCR helpers
# ---------------------------------------------------------------------------

def run_ocr(slide_path: Path, cache: bool = True) -> List[OcrBox]:
    """Run easyocr on *slide_path* and return axis-aligned bounding boxes.

    Results are cached beside the slide.  ``verbose=False`` suppresses
    easyocr's progress bar (its block glyphs crash the Windows cp1252 console).
    """
    cache_file = cache_path_for(slide_path, ".ocr.json")
    if cache and cache_file.exists():
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        return [OcrBox(text=d["text"], conf=d["conf"], box=tuple(d["box"])) for d in data]

    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    import easyocr  # lazy: heavy import, not needed when regions are all overridden

    reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    boxes: List[OcrBox] = []
    for poly, text, conf in reader.readtext(str(slide_path)):
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        boxes.append(
            OcrBox(
                text=text.strip(),
                conf=round(float(conf), 3),
                box=(int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))),
            )
        )

    if cache:
        cache_file.write_text(
            json.dumps(
                [{"text": b.text, "conf": b.conf, "box": list(b.box)} for b in boxes],
                indent=2,
            ),
            encoding="utf-8",
        )
    return boxes


# ---------------------------------------------------------------------------
# Detection helpers
# ---------------------------------------------------------------------------

def _detect_options(ocr: List[OcrBox]) -> Dict[str, Box]:
    """Pick the highest-confidence box for each option letter from OCR results."""
    found: Dict[str, Tuple[float, Box]] = {}
    for b in ocr:
        m = _OPTION_RE.match(b.text)
        if not m:
            continue
        letter = m.group(1).upper()
        if letter not in found or b.conf > found[letter][0]:
            found[letter] = (b.conf, b.box)
    return {k: v[1] for k, v in found.items()}


def _detect_question(ocr: List[OcrBox], options: Dict[str, Box], height: int) -> Optional[Box]:
    """Merge non-option text boxes in the top band into one question bounding box."""
    option_top = min((b[1] for b in options.values()), default=height)
    candidates = [
        b.box
        for b in ocr
        if not _OPTION_RE.match(b.text)
        and b.box[1] < option_top                      # above the options
        and (b.box[2] - b.box[0]) > 0.15 * height      # ignore tiny marks / watermarks
        and b.box[3] < 0.45 * height                   # in the upper portion of the slide
    ]
    return union_boxes(candidates) if candidates else None


def _free_area(size: Tuple[int, int], question: Optional[Box], options: Dict[str, Box]) -> Box:
    """Return the largest sensible blank rectangle: right of options, below the question."""
    w, h = size
    margin = int(0.03 * w)
    top = (question[3] if question else int(0.25 * h)) + margin
    opt_right = max((b[2] for b in options.values()), default=int(0.35 * w))
    left = min(opt_right + margin, int(0.40 * w))
    return (left, top, w - margin, h - margin)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def resolve_layout(
    slide_path: Path,
    size: Tuple[int, int],
    overrides: RegionOverrides,
    option_labels: Optional[List[str]] = None,
    use_ocr: bool = True,
    cache: bool = True,
) -> Layout:
    """Resolve every region via OCR, applying manual overrides on top.

    OCR is skipped entirely when all required regions are already overridden,
    so a fully-specified pack renders with no heavy ML dependency.
    """
    need_detection = use_ocr and (
        overrides.question is None
        or overrides.write_area is None
        or (option_labels and any(lbl not in overrides.options for lbl in option_labels))
    )

    ocr: List[OcrBox] = []
    if need_detection:
        try:
            ocr = run_ocr(slide_path, cache=cache)
        except Exception as exc:
            print(f"[layout] OCR unavailable ({exc}); using overrides/defaults")

    options = _detect_options(ocr)
    options.update({k: v for k, v in overrides.options.items() if v})

    question = overrides.question or _detect_question(ocr, options, size[1])
    write_area = overrides.write_area or _free_area(size, question, options)

    return Layout(size=size, question=question, options=options, write_area=write_area)
