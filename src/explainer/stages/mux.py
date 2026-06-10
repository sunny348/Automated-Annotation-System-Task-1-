"""Stage 6 — Attach the narration to the rendered frames and produce the final mp4.

Re-encodes the silent temp video to H.264 (``yuv420p`` for broad playback
compatibility) and mixes in AAC audio.  ``-shortest`` trims the output to
whichever stream is shorter, so video and audio always stay in sync even if
the render added a few frames of tail.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from ..config import VideoConfig


def mux(
    video_path: Path,
    audio_path: Path,
    out_path: Path,
    ffmpeg: str,
    video: VideoConfig,
) -> Path:
    """Combine *video_path* (silent) and *audio_path* into *out_path* (mp4).

    Uses libx264 at the configured CRF (default 18 ≈ visually lossless) and
    AAC at 192 kbps.  The output directory is created if it does not exist.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-y",
        "-i", str(video_path),
        "-i", str(audio_path),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", str(video.crf), "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg mux failed:\n{proc.stderr[-2000:]}")
    return out_path
