"""File-content caching utilities.

Provides a uniform convention for content-hashed cache files used throughout
the pipeline (Whisper transcripts, easyocr results, etc.).

Both helpers were previously duplicated across two stage modules:
- ``stages/transcribe.py`` had ``_audio_hash`` + ``_cache_path``
- ``stages/layout.py``    had its own ``_ocr_cache_path``

Centralising them here means the convention (SHA-1, append-suffix naming)
is defined once and consistent everywhere.

No heavy dependencies — stdlib only.
"""
from __future__ import annotations

import hashlib
from pathlib import Path


def content_hash(path: Path, length: int = 16) -> str:
    """Return the first *length* hex characters of the SHA-1 of *path*'s bytes.

    Used to key cache files so that changing the source file (e.g. re-recording
    the narration) automatically invalidates the cached transcript.
    """
    h = hashlib.sha1()
    h.update(path.read_bytes())
    return h.hexdigest()[:length]


def cache_path_for(source: Path, suffix: str) -> Path:
    """Return the conventional cache path for *source* with the given *suffix*.

    Convention: the cache file sits beside its source and its name is the
    source filename with *suffix* appended (not replacing the extension).

    Examples::

        cache_path_for(Path("audio.mp3"),  ".transcript.json")
        # → Path("audio.mp3.transcript.json")

        cache_path_for(Path("slide.png"),  ".ocr.json")
        # → Path("slide.png.ocr.json")
    """
    return source.with_suffix(source.suffix + suffix)
