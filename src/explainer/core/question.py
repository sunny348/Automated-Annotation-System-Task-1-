"""The *question pack* schema and loader.

A question pack is a self-contained folder::

    questions/<name>/
        slide.png        # the quiz/PPT slide image
        audio.mp3        # the teacher's narration
        solution.json    # this schema — the only thing you author per question

``solution.json`` lists, in chronological order, the visual *events* to draw
and the spoken *anchor* phrase that times each one.  No pixel coordinates or
timestamps are required: regions are found by OCR and times by alignment.
Both can be overridden in ``regions`` when you want pixel-perfect control.

This module is intentionally import-light (stdlib only) so it can be used in
tests without triggering any heavy ML dependency.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# (x1, y1, x2, y2) in original slide pixels — top-left origin.
Box = Tuple[int, int, int, int]


@dataclass
class Event:
    """One visual event on screen, timed by a spoken anchor phrase.

    Attributes:
        type:   ``"highlight"`` — flash a box over *target* while anchor is said.
                ``"write"``     — hand-write *text* into the free drawing area.
                ``"circle"``    — draw a hand-drawn ring around *target* (the answer).
        anchor: Short phrase the teacher says near this event; the aligner
                fuzzy-matches it against the word-timed transcript.
        target: ``"question"`` or ``"option:A"``..``"option:D"`` (highlight/circle).
        text:   The math/text line to hand-write (write events only).
        hold:   Extra seconds to keep a highlight visible after the anchor ends.
    """

    type: str
    anchor: str
    target: Optional[str] = None
    text: Optional[str] = None
    hold: float = 0.0

    def __post_init__(self) -> None:
        if self.type not in {"highlight", "write", "circle"}:
            raise ValueError(f"unknown event type: {self.type!r}")
        if self.type == "write" and not self.text:
            raise ValueError("'write' events require a 'text' field")
        if self.type in {"highlight", "circle"} and not self.target:
            raise ValueError(f"'{self.type}' events require a 'target' field")


@dataclass
class RegionOverrides:
    """Optional manual pixel boxes that bypass / correct OCR detection.

    Any field left as ``None`` falls back to automatic OCR detection.
    Providing all three fields skips easyocr entirely (useful in CI or when
    the slide layout is unusual).
    """

    question: Optional[Box] = None
    options: Dict[str, Box] = field(default_factory=dict)
    write_area: Optional[Box] = None


@dataclass
class QuestionPack:
    """A loaded ``solution.json`` plus the resolved paths to its assets."""

    root: Path
    title: str
    slide_path: Path
    audio_path: Path
    answer_option: Optional[str]
    events: List[Event]
    regions: RegionOverrides

    @property
    def anchors(self) -> List[str]:
        """Anchor phrases in chronological order — the alignment stage's input."""
        return [e.anchor for e in self.events]


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

def _as_box(value) -> Optional[Box]:
    if value is None:
        return None
    if len(value) != 4:
        raise ValueError(f"a region box must have exactly 4 numbers, got {value!r}")
    return tuple(int(v) for v in value)  # type: ignore[return-value]


def load_pack(path: str | Path) -> QuestionPack:
    """Load and validate a question pack from its folder or ``solution.json`` path."""
    path = Path(path)
    root = path if path.is_dir() else path.parent
    json_path = path if path.is_file() else root / "solution.json"
    data = json.loads(json_path.read_text(encoding="utf-8"))

    slide = root / data.get("slide", "slide.png")
    audio = root / data.get("audio", "audio.mp3")
    if not slide.exists():
        raise FileNotFoundError(f"slide not found: {slide}")
    if not audio.exists():
        raise FileNotFoundError(f"audio not found: {audio}")

    events = [Event(**e) for e in data["events"]]

    reg = data.get("regions", {}) or {}
    regions = RegionOverrides(
        question=_as_box(reg.get("question")),
        options={k: _as_box(v) for k, v in (reg.get("options") or {}).items()},
        write_area=_as_box(reg.get("write_area")),
    )

    return QuestionPack(
        root=root,
        title=data.get("title", root.name),
        slide_path=slide,
        audio_path=audio,
        answer_option=data.get("answer_option"),
        events=events,
        regions=regions,
    )
