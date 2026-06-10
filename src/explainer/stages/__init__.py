"""Pipeline stage implementations — one module per processing step.

Each stage is independently importable and testable.  The orchestrator
(:mod:`explainer.pipeline`) wires them together in order:

    Stage 1 — :mod:`.transcribe`  Whisper speech-to-text → word timestamps
    Stage 2 — :mod:`.align`       fuzzy anchor → match windows
    Stage 3a — :mod:`.timeline`   events + matches → timed storyboard
    Stage 3b — :mod:`.layout`     OCR + overrides → pixel regions
    Stage 4 — :mod:`.render`      composite frames → silent mp4
    Stage 5 — :mod:`.audio`       WPE dereverberation
    Stage 6 — :mod:`.mux`         ffmpeg video + audio → final mp4

Typical callers use :func:`explainer.pipeline.build_video` rather than
importing individual stages directly.
"""
from .align import align_events
from .audio import dereverb
from .layout import resolve_layout
from .mux import mux
from .render import Renderer
from .timeline import build_timeline
from .transcribe import transcribe

__all__ = [
    "align_events",
    "build_timeline",
    "dereverb",
    "mux",
    "Renderer",
    "resolve_layout",
    "transcribe",
]
