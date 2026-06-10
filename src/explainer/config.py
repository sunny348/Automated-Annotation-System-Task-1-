"""Typed configuration for the explainer-video pipeline.

Everything that controls *how* a video looks or renders lives here as a
frozen dataclass with sensible defaults.  Nothing in the pipeline hard-codes
a colour, a font size, or a path — the same code renders any question pack.
Values can be overridden per-run from the CLI or by constructing the
dataclasses directly:

    from dataclasses import replace
    from explainer.config import AppConfig, VideoConfig

    cfg = AppConfig()
    cfg = replace(cfg, video=replace(cfg.video, width=3840, height=2160))

``ffmpeg`` binary resolution and audio I/O helpers live in
:mod:`explainer.utils.ffmpeg` so they can be reused without importing the
full config.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Tuple

from .utils.ffmpeg import find_ffmpeg

# Font asset bundled inside the package so it ships with pip install.
# Downloaded on first use if the file is missing (see rendering/handwriting.py).
_FONT_PATH = Path(__file__).resolve().parent / "assets" / "fonts" / "PatrickHand-Regular.ttf"


@dataclass(frozen=True)
class VideoConfig:
    """Output canvas + timing settings."""

    width: int = 1920          # target render width (slide is scaled to fit)
    height: int = 1080         # target render height
    fps: int = 30
    crf: int = 18              # libx264 quality (lower = better, 18 ≈ visually lossless)


@dataclass(frozen=True)
class StyleConfig:
    """Colours, fonts and animation feel.  RGB tuples (Pillow convention)."""

    # Handwriting
    pen_color: Tuple[int, int, int] = (12, 110, 60)      # deep green ink
    font_size: int = 56                                   # px at 1080p
    line_spacing: float = 1.55                            # multiple of font size
    chars_per_second: float = 14.0                        # writing speed
    jitter_px: int = 2                                    # baseline wobble for "hand" feel
    pen_tip_radius: int = 5                               # the moving ink dot

    # Highlights / answer marking
    highlight_color: Tuple[int, int, int] = (255, 214, 0)
    highlight_alpha: int = 90                             # 0-255 fill opacity
    highlight_pad: int = 14                               # px padding around detected box
    circle_color: Tuple[int, int, int] = (220, 30, 30)
    circle_width: int = 6

    # Handwriting font — PatrickHand TTF bundled in assets/fonts/.
    # Downloaded from Google Fonts on first use if the file is absent.
    font_path: Path = field(default=_FONT_PATH)
    font_url: str = (
        "https://github.com/google/fonts/raw/main/ofl/patrickhand/PatrickHand-Regular.ttf"
    )


@dataclass(frozen=True)
class TranscriptConfig:
    """Speech-to-text settings."""

    whisper_model: str = "base"   # tiny/base/small/medium/large
    cache: bool = True            # cache transcripts next to the audio


@dataclass(frozen=True)
class DereverbConfig:
    """WPE dereverberation of the narration (see :mod:`explainer.stages.audio`).

    ``taps`` is the key strength knob: the prediction filter must span the
    room's reverb tail, so longer taps remove more echo (at more compute).
    """

    enabled: bool = True
    sample_rate: int = 32000   # voice bandwidth; keeps WPE memory low
    stft_size: int = 512
    stft_shift: int = 256
    taps: int = 50             # filter length; ↑ = more dereverb
    delay: int = 3             # protects the direct signal from being whitened
    iterations: int = 5
    block_seconds: float = 6.0     # WPE runs per block to bound peak memory…
    overlap_seconds: float = 1.5   # …stitched with a linear crossfade


@dataclass(frozen=True)
class AppConfig:
    """Top-level config bundling every section.

    ``ffmpeg`` is resolved at construction time via
    :func:`~explainer.utils.ffmpeg.find_ffmpeg`: checks ``EXPLAINER_FFMPEG``
    env var → PATH → Windows install locations.
    """

    video: VideoConfig = field(default_factory=VideoConfig)
    style: StyleConfig = field(default_factory=StyleConfig)
    transcript: TranscriptConfig = field(default_factory=TranscriptConfig)
    dereverb: DereverbConfig = field(default_factory=DereverbConfig)
    ffmpeg: str = field(default_factory=find_ffmpeg)
