"""Stage 3a — Turn aligned anchors into a concrete, timed storyboard.

Given the question pack's events and the word-timed transcript this module
produces a list of :class:`TimedEvent` with absolute ``start`` / ``anim_end``
/ ``end`` seconds.  Writing speed and hold times come from
:class:`~explainer.config.StyleConfig`, so the same logic correctly times any
narration without any hard-coded numbers.

Event timing rules
------------------
``highlight``
    Starts when the anchor begins; ``anim_end`` is when the anchor ends;
    ``end`` adds an optional *hold* so the highlight lingers after speaking.

``write``
    Starts when the anchor begins; ``anim_end`` is computed from text length
    and ``chars_per_second`` (capped to fit before the next event).  The
    written work persists to the end of the video (``end = duration``).

``circle``
    Starts when the anchor begins; sweeps to full ring in 1.2 s.  The answer
    ring persists to the end of the video (``end = duration``).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

from ..config import StyleConfig
from ..core.question import Event, QuestionPack
from ..core.transcript import Transcript
from .align import align_events


@dataclass
class TimedEvent:
    """An event placed on the absolute timeline (all times in seconds).

    Attributes:
        event:    The source :class:`~explainer.core.question.Event`.
        start:    When it first appears / starts animating.
        anim_end: When its animation (writing / circling) completes.
        end:      When it disappears from the screen.
        score:    Alignment confidence (0–1), logged for diagnostics.
    """

    event: Event
    start: float
    anim_end: float
    end: float
    score: float


def build_timeline(
    pack: QuestionPack,
    transcript: Transcript,
    duration: float,
    style: StyleConfig,
) -> List[TimedEvent]:
    """Align every event in *pack* to the narration and return the timed storyboard."""
    matches = align_events(pack.anchors, transcript.words)
    starts = [m.start for m in matches]
    timed: List[TimedEvent] = []

    for i, (event, match) in enumerate(zip(pack.events, matches)):
        start = match.start
        next_start = starts[i + 1] if i + 1 < len(starts) else duration

        if event.type == "write":
            # Reveal long enough to read, but finish before the next event.
            natural = len(event.text or "") / max(1.0, style.chars_per_second) + 0.4
            gap = max(0.6, next_start - start - 0.15)
            anim_end = start + min(natural, gap)
            end = duration                       # written work stays on screen
        elif event.type == "highlight":
            anim_end = match.end
            end = match.end + event.hold
        else:  # circle
            anim_end = start + 1.2
            end = duration                       # answer ring stays on screen

        timed.append(TimedEvent(event=event, start=start, anim_end=anim_end,
                                end=end, score=match.score))

    return timed
