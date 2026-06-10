"""Unit tests for Stage 2 — fuzzy anchor alignment.

Alignment is the heart of the sync mechanism, so it has the most coverage.
Tests use synthetic word-timed transcripts (no Whisper, no audio files needed).
"""
from __future__ import annotations

from explainer.stages.align import align_events, best_window, normalize
from tests.conftest import make_words


def test_normalize_strips_punctuation_and_lowercases():
    assert normalize("Under-Root, of  25.") == ["under", "root", "of", "25"]


def test_best_window_finds_exact_phrase_time():
    words = make_words([
        ("Hello", 0.0, 0.5), ("the", 0.5, 0.8), ("distance", 0.8, 1.3),
        ("formula", 1.3, 1.9), ("is", 1.9, 2.1), ("used", 2.1, 2.5),
    ])
    m = best_window("distance formula", words)
    assert m.start == 0.8 and m.end == 1.9
    assert m.score > 0.9


def test_best_window_tolerates_extra_words_in_transcript():
    words = make_words([
        ("under", 5.0, 5.4), ("the", 5.4, 5.6),
        ("root", 5.6, 6.0), ("twenty", 6.0, 6.5),
    ])
    m = best_window("under root", words)
    assert m.start == 5.0
    assert m.score > 0.6


def test_align_events_is_monotonic_for_recurring_phrase():
    # "5 units" appears twice; the option highlight must bind the first
    # occurrence and the final answer the second — strict forward search.
    words = make_words([
        ("options", 8.0, 8.4), ("are", 8.4, 8.6),
        ("5", 9.0, 9.3), ("units", 9.3, 9.8),          # first occurrence
        ("answer", 60.0, 60.5), ("is", 60.5, 60.8),
        ("5", 61.0, 61.3), ("units", 61.3, 61.9),       # second occurrence
    ])
    matches = align_events(
        ["options are", "5 units", "answer is", "5 units"], words
    )
    assert matches[1].start == 9.0    # option highlight → first "5 units"
    assert matches[3].start == 61.0   # final answer → second "5 units"
    # Times must be non-decreasing.
    starts = [m.start for m in matches]
    assert starts == sorted(starts)
