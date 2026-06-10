"""Speech-to-text data models.

Keeping these types in ``core`` (separate from ``stages.transcribe``) means
that downstream stages — align, timeline — can import just the data shapes
without transitively pulling in Whisper, torch, or any ML library.

These are plain dataclasses with no external dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List


@dataclass
class Word:
    """A single spoken word with its start/end timestamps (seconds)."""

    word: str
    start: float
    end: float


@dataclass
class Transcript:
    """Complete narration: raw text and a flat, word-timed list.

    ``words`` is produced by Whisper with ``word_timestamps=True``; each word
    carries start/end so the alignment stage can pin visual events to exact
    moments in the audio.
    """

    text: str
    words: List[Word]

    @property
    def duration(self) -> float:
        """Length of the narration in seconds (end time of the last word)."""
        return self.words[-1].end if self.words else 0.0
