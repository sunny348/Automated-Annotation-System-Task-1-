"""Unit tests for pack loading/validation (core.question) and timeline construction.

Uses temporary directories and synthetic transcripts — no real audio,
Whisper, or network access required.
"""
from __future__ import annotations

import json

import pytest

from explainer.config import StyleConfig
from explainer.core.question import Event, load_pack
from explainer.core.transcript import Transcript
from explainer.stages.timeline import build_timeline
from tests.conftest import make_words


# ---------------------------------------------------------------------------
# Event validation
# ---------------------------------------------------------------------------

def test_write_event_requires_text_field():
    with pytest.raises(ValueError, match="text"):
        Event(type="write", anchor="a")


def test_highlight_event_requires_target_field():
    with pytest.raises(ValueError, match="target"):
        Event(type="highlight", anchor="a")


def test_unknown_event_type_is_rejected():
    with pytest.raises(ValueError, match="unknown event type"):
        Event(type="bogus", anchor="a")


# ---------------------------------------------------------------------------
# Pack loading
# ---------------------------------------------------------------------------

def _write_pack(tmp_path):
    """Write a minimal but valid question pack to *tmp_path*."""
    (tmp_path / "slide.png").write_bytes(b"x")
    (tmp_path / "audio.mp3").write_bytes(b"x")
    (tmp_path / "solution.json").write_text(json.dumps({
        "title": "Test",
        "answer_option": "C",
        "regions": {"question": [1, 2, 3, 4]},
        "events": [
            {"type": "highlight", "target": "option:A", "anchor": "3 units", "hold": 0.5},
            {"type": "write",     "anchor": "distance formula", "text": "d = sqrt(x)"},
            {"type": "circle",    "target": "option:C", "anchor": "option c"},
        ],
    }))
    return tmp_path


def test_load_pack_parses_all_fields(tmp_path):
    pack = load_pack(_write_pack(tmp_path))
    assert pack.answer_option == "C"
    assert pack.regions.question == (1, 2, 3, 4)
    assert pack.anchors == ["3 units", "distance formula", "option c"]


# ---------------------------------------------------------------------------
# Timeline construction
# ---------------------------------------------------------------------------

def test_build_timeline_assigns_correct_time_windows(tmp_path):
    pack = load_pack(_write_pack(tmp_path))
    words = make_words([
        ("3", 8.0, 8.3), ("units", 8.3, 8.8),
        ("distance", 20.0, 20.5), ("formula", 20.5, 21.0),
        ("option", 60.0, 60.4), ("c", 60.4, 60.8),
    ])
    transcript = Transcript(text="…", words=words)
    timed = build_timeline(pack, transcript, duration=70.0, style=StyleConfig())

    by_type = {te.event.type: te for te in timed}

    # highlight ends shortly after spoken (anchor end + hold configured as 0.5 s).
    assert by_type["highlight"].end == pytest.approx(8.8 + 0.5)

    # Written work and the answer ring persist to the end of the video.
    assert by_type["write"].end == 70.0
    assert by_type["circle"].end == 70.0

    # Writing starts exactly when "distance formula" is said.
    assert by_type["write"].start == pytest.approx(20.0)
