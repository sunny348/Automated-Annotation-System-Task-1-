"""Core domain models for the explainer pipeline.

This sub-package contains *only* data schemas — no heavy dependencies
(no Whisper, no OpenCV, no easyocr).  Every other sub-package may import
from here without pulling in expensive transitive dependencies.

Typical imports::

    from explainer.core.question import QuestionPack, load_pack
    from explainer.core.transcript import Transcript, Word
"""
from .question import Box, Event, QuestionPack, RegionOverrides, load_pack
from .transcript import Transcript, Word

__all__ = [
    "Box",
    "Event",
    "QuestionPack",
    "RegionOverrides",
    "load_pack",
    "Transcript",
    "Word",
]
