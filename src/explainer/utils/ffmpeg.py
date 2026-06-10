"""ffmpeg utility functions.

Handles three concerns that previously lived in different modules:

* **Binary resolution** — finding a usable ffmpeg executable
  (was ``config._default_ffmpeg``).
* **PATH injection** — ensuring ffmpeg's directory is on ``PATH`` so that
  Whisper (which shells out to ffmpeg) can find it
  (was ``stages/transcribe._ensure_ffmpeg_on_path``).
* **Audio I/O** — decoding any audio file to a float32 ndarray and encoding
  back to PCM wav, both piped through ffmpeg subprocess
  (was ``stages/audio._decode_mono`` + ``._encode``).

All functions are pure: they read/write files or environment variables, take
no global state, and carry no stage-specific logic.

Import rule: stdlib + numpy only.  No imports from config, core, or stages.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

# Project root is three parents above this file:
#   utils/ffmpeg.py → utils/ → explainer/ → src/ → project root
_PROJECT_ROOT = Path(__file__).resolve().parents[3]


# ---------------------------------------------------------------------------
# Binary resolution
# ---------------------------------------------------------------------------

def find_ffmpeg() -> str:
    """Return a path to a usable ffmpeg binary.

    Resolution order:
    1. ``EXPLAINER_FFMPEG`` environment variable.
    2. ``ffmpeg`` found on ``PATH`` via ``shutil.which``.
    3. Any ``ffmpeg.exe`` found recursively under the project root
       (covers local Windows installs dropped into the repo).
    4. The literal string ``"ffmpeg"`` as a last resort — error surfaces at
       call time with a clear ffmpeg error message.
    """
    env = os.environ.get("EXPLAINER_FFMPEG")
    if env:
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    for guess in _PROJECT_ROOT.glob("**/ffmpeg.exe"):
        return str(guess)
    return "ffmpeg"


def ensure_on_path(ffmpeg: str) -> None:
    """Add *ffmpeg*'s parent directory to ``PATH`` if it isn't already there.

    Whisper shells out to ffmpeg; this ensures it can find the binary even
    when the user pointed ``EXPLAINER_FFMPEG`` at a non-PATH location.
    """
    ffmpeg_dir = os.path.dirname(ffmpeg)
    if ffmpeg_dir and ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] += os.pathsep + ffmpeg_dir


# ---------------------------------------------------------------------------
# Audio I/O
# ---------------------------------------------------------------------------

def decode_mono(in_path: Path, ffmpeg: str, sr: int) -> np.ndarray:
    """Decode any audio file to a mono float32 ndarray via ffmpeg.

    Args:
        in_path: Source audio file (any format ffmpeg understands).
        ffmpeg:  Path to the ffmpeg binary.
        sr:      Target sample rate in Hz.

    Returns:
        1-D float32 array of audio samples normalised to roughly ±1.

    Raises:
        RuntimeError: If ffmpeg exits with a non-zero status.
    """
    cmd = [
        ffmpeg, "-v", "error",
        "-i", str(in_path),
        "-ac", "1", "-ar", str(sr),
        "-f", "f32le", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"ffmpeg decode failed:\n{proc.stderr.decode(errors='ignore')[-1500:]}"
        )
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def encode_wav(samples: np.ndarray, out_path: Path, ffmpeg: str, sr: int) -> Path:
    """Write a mono float32 ndarray to *out_path* as 16-bit PCM wav via ffmpeg.

    Args:
        samples:  1-D float32 audio array.
        out_path: Destination wav path (parent directories are created if needed).
        ffmpeg:   Path to the ffmpeg binary.
        sr:       Sample rate of *samples* in Hz.

    Returns:
        *out_path* (for chaining).

    Raises:
        RuntimeError: If ffmpeg exits with a non-zero status.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg, "-y", "-v", "error",
        "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
        "-c:a", "pcm_s16le", str(out_path),
    ]
    proc = subprocess.run(
        cmd, input=samples.astype(np.float32).tobytes(), capture_output=True
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"ffmpeg encode failed:\n{proc.stderr.decode(errors='ignore')[-1500:]}"
        )
    return out_path
