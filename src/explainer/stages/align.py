"""Stage 2 — Map anchor phrases to real timestamps in the narration.

The pipeline is fully data-driven because no event carries a hard-coded
timestamp.  Instead, every event in ``solution.json`` names a short *anchor*
— a phrase the teacher says near that moment (e.g. ``"under root 25"``).
This module fuzzy-matches each anchor against the word-timed transcript and
returns the matching time window.

Matching properties
-------------------
* **Fuzzy** — uses :class:`difflib.SequenceMatcher` so loose anchors and
  minor Whisper transcription errors still line up correctly.
* **Monotonic** — :func:`align_events` walks events in chronological order
  and only searches *forward* from the previous match.  This resolves
  recurring phrases (e.g. ``"5 units"`` in both an option and the final
  answer) to the correct occurrence without any ambiguity.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import List, Sequence

from ..core.transcript import Word

_NORM_RE = re.compile(r"[^a-z0-9 ]+")


def normalize(text: str) -> List[str]:
    """Lower-case, strip punctuation, collapse whitespace → list of tokens."""
    text = _NORM_RE.sub(" ", text.lower())
    return text.split()


@dataclass
class Match:
    """Result of aligning one anchor phrase: its time window and match quality."""

    start: float
    end: float
    score: float       # 0..1 SequenceMatcher ratio of the best matching window
    word_index: int    # index in the transcript of the window's first word


def _word_tokens(words: Sequence[Word]) -> List[str]:
    # One normalised token per Whisper word (Whisper words may contain spaces).
    return [(" ".join(normalize(w.word)) or w.word.lower()) for w in words]


def best_window(
    anchor: str,
    words: Sequence[Word],
    tokens: Sequence[str] | None = None,
    start_idx: int = 0,
) -> Match:
    """Find the transcript window that best matches *anchor* at or after *start_idx*.

    Tries several window lengths around the anchor's token count to tolerate
    extra or missing words, scoring each candidate with a sequence-similarity
    ratio.  Always returns the highest-scoring window found.
    """
    if not words:
        raise ValueError("cannot align against an empty transcript")

    tokens = list(tokens) if tokens is not None else _word_tokens(words)
    anchor_tokens = normalize(anchor)
    if not anchor_tokens:
        raise ValueError("anchor is empty after normalisation")
    anchor_str = " ".join(anchor_tokens)
    n = len(anchor_tokens)

    best = Match(start=words[0].start, end=words[0].end, score=-1.0, word_index=start_idx)
    # Allow the window to be slightly shorter or longer than the anchor phrase.
    for size in {max(1, n - 1), n, n + 1, n + 2}:
        for i in range(start_idx, len(words) - size + 1):
            window = " ".join(tokens[i : i + size])
            score = SequenceMatcher(None, anchor_str, window).ratio()
            if score > best.score:
                best = Match(
                    start=words[i].start,
                    end=words[i + size - 1].end,
                    score=score,
                    word_index=i,
                )
    return best


def align_events(anchors: Sequence[str], words: Sequence[Word]) -> List[Match]:
    """Align a chronological list of anchors, searching strictly forward.

    Each anchor's search begins one word before the previous match ended
    (a small look-back buffer) so closely-spaced events don't starve each
    other, while still preventing a later anchor from matching an earlier
    occurrence of the same phrase.
    """
    tokens = _word_tokens(words)
    matches: List[Match] = []
    cursor = 0
    for anchor in anchors:
        m = best_window(anchor, words, tokens=tokens, start_idx=cursor)
        matches.append(m)
        # Advance cursor past this match; tiny look-back tolerates close events.
        cursor = max(cursor, m.word_index + 1 - 1)
        cursor = min(m.word_index + 1, len(words) - 1)
    return matches
