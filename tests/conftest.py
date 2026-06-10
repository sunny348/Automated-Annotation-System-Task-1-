"""Shared test fixtures and helpers.

``font_path`` — resolves a TrueType font so handwriting tests run without
a network download.  The fixture checks the bundled package asset first,
then common system-font locations, and skips the test if none is found.

``make_words`` — builds a synthetic word-timed transcript from
``(word, start, end)`` tuples so alignment/timeline tests need no real audio.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from explainer.core.transcript import Word

# Candidates in priority order.
# First entry: font bundled inside the installed package (src/explainer/assets/).
_FONT_CANDIDATES = [
    Path(__file__).resolve().parents[1] / "src" / "explainer" / "assets" / "fonts" / "PatrickHand-Regular.ttf",
    Path(r"C:\Windows\Fonts\arial.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    Path("/Library/Fonts/Arial.ttf"),
]


@pytest.fixture
def font_path() -> str:
    for p in _FONT_CANDIDATES:
        if p.exists():
            return str(p)
    pytest.skip("no TrueType font available for handwriting tests")


def make_words(spec: list[tuple[str, float, float]]) -> list[Word]:
    """Build a word-timed transcript from ``(word, start, end)`` tuples."""
    return [Word(word=w, start=s, end=e) for w, s, e in spec]
