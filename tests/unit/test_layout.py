"""Unit tests for Stage 3b — slide layout detection.

Uses real easyocr output boxes from the demo slide (captured once; tests
never run easyocr themselves).  The ``resolve_layout`` test verifies that OCR
is skipped entirely when all regions are manually overridden.
"""
from __future__ import annotations

from explainer.core.question import RegionOverrides
from explainer.stages.layout import (
    OcrBox,
    _detect_options,
    _detect_question,
    _free_area,
    resolve_layout,
)

# Boxes that easyocr produced for the distance-question slide (2667 × 1500 px).
DEMO_OCR = [
    OcrBox("P",                                                           0.51, (2439, 63,   2523, 154)),
    OcrBox("Find the distance between the points A (1, 2) and (4,6).",   0.86, (56,   135,  1864, 237)),
    OcrBox("(A) 3 units",                                                 0.99, (55,   295,  404,  386)),
    OcrBox("(B) 4 units",                                                 0.68, (53,   407,  402,  500)),
    OcrBox("(C) 5 units",                                                 0.74, (52,   517,  405,  614)),
    OcrBox("(D) 6 units",                                                 0.89, (53,   630,  407,  723)),
    OcrBox("",                                                            0.0,  (1061, 552,  1351, 745)),  # watermark
]
SIZE = (2667, 1500)


def test_detect_options_finds_all_four_letters():
    opts = _detect_options(DEMO_OCR)
    assert set(opts) == {"A", "B", "C", "D"}
    assert opts["C"] == (52, 517, 405, 614)


def test_detect_question_merges_only_top_band_text():
    opts = _detect_options(DEMO_OCR)
    q = _detect_question(DEMO_OCR, opts, SIZE[1])
    # The question line only — not the watermark "P" in the corner.
    assert q == (56, 135, 1864, 237)


def test_free_area_is_right_of_options_and_below_question():
    opts = _detect_options(DEMO_OCR)
    q = _detect_question(DEMO_OCR, opts, SIZE[1])
    area = _free_area(SIZE, q, opts)
    assert area[0] > max(b[2] for b in opts.values())   # left edge is right of all options
    assert area[1] > q[3]                                # top is below the question
    assert area[2] <= SIZE[0] and area[3] <= SIZE[1]     # stays within the slide


def test_resolve_layout_skips_ocr_when_all_regions_are_overridden():
    overrides = RegionOverrides(
        question=(10, 10, 100, 50),
        options={"A": (0, 0, 1, 1)},
        write_area=(200, 200, 800, 800),
    )
    # slide_path=None would crash easyocr, but it should never be called
    # because every needed region is already supplied via overrides.
    layout = resolve_layout(
        slide_path=None, size=SIZE, overrides=overrides, option_labels=["A"]
    )
    assert layout.question == (10, 10, 100, 50)
    assert layout.write_area == (200, 200, 800, 800)
