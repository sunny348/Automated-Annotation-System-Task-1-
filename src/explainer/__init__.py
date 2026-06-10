"""explainer — a data-driven explainer-video generator.

Given a quiz/PPT slide and a teacher's audio narration, produce an MP4 in
which the question and options are highlighted as the narrator refers to them,
and the worked solution is hand-written into the slide's blank space, synced
to speech.

Public API::

    from explainer import build_video
    build_video("questions/distance", "output/distance.mp4")

    # Custom config:
    from explainer import build_video, AppConfig, VideoConfig
    cfg = AppConfig(video=VideoConfig(width=3840, height=2160, fps=60))
    build_video("questions/distance", "output/distance_4k.mp4", cfg=cfg)

Package layout::

    explainer/
    ├── config.py          — typed dataclasses for all settings
    ├── pipeline.py        — 6-stage orchestrator (build_video)
    ├── cli.py             — argparse entry point
    ├── core/              — import-light domain models (no ML deps)
    │   ├── question.py    — QuestionPack, Event, RegionOverrides, load_pack
    │   └── transcript.py  — Word, Transcript
    ├── stages/            — one module per pipeline stage
    │   ├── transcribe.py  — Stage 1: Whisper speech-to-text
    │   ├── align.py       — Stage 2: fuzzy anchor matching
    │   ├── timeline.py    — Stage 3a: events → timed storyboard
    │   ├── layout.py      — Stage 3b: OCR → pixel regions
    │   ├── render.py      — Stage 4: frame composition → silent mp4
    │   ├── audio.py       — Stage 5: WPE dereverberation
    │   └── mux.py         — Stage 6: ffmpeg video+audio → final mp4
    └── rendering/         — hand-drawn math markup engine
        └── handwriting.py — parse_line, draw_line, ensure_font
"""
from .config import AppConfig, StyleConfig, TranscriptConfig, VideoConfig
from .core.question import QuestionPack, load_pack
from .pipeline import build_video

__all__ = [
    "build_video",
    "load_pack",
    "QuestionPack",
    "AppConfig",
    "VideoConfig",
    "StyleConfig",
    "TranscriptConfig",
]
__version__ = "1.0.0"
