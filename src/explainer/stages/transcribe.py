"""Stage 1 — Speech-to-text via OpenAI Whisper.

Returns the narration as a flat, word-timed list so the alignment stage can
pin every anchor phrase to an exact second.  Whisper is imported lazily so
unit tests that use cached/synthetic transcripts never need torch installed.

Results are cached to ``<audio>.transcript.json``, keyed by the audio file's
SHA-1 content hash plus the model name, so re-running the pipeline is instant
and fully offline once the cache is warm.

Data models (:class:`~explainer.core.transcript.Word`,
:class:`~explainer.core.transcript.Transcript`) live in
:mod:`explainer.core.transcript` so they can be imported without pulling in
Whisper as a transitive dependency.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..config import TranscriptConfig
from ..core.transcript import Transcript, Word
from ..utils.cache import cache_path_for, content_hash
from ..utils.ffmpeg import ensure_on_path


def transcribe(
    audio_path: str | Path,
    cfg: TranscriptConfig | None = None,
    ffmpeg: str | None = None,
) -> Transcript:
    """Transcribe *audio_path* and return a word-timed :class:`~explainer.core.transcript.Transcript`.

    Uses a content-hashed cache unless ``cfg.cache`` is ``False``.
    On a cache hit the function is instant and needs no GPU or network.
    """
    cfg = cfg or TranscriptConfig()
    audio_path = Path(audio_path)
    if ffmpeg:
        ensure_on_path(ffmpeg)

    cache = cache_path_for(audio_path, ".transcript.json")
    digest = content_hash(audio_path)
    if cfg.cache and cache.exists():
        data = json.loads(cache.read_text(encoding="utf-8"))
        if data.get("hash") == digest and data.get("model") == cfg.whisper_model:
            words = [Word(**w) for w in data["words"]]
            return Transcript(text=data["text"], words=words)

    import whisper  # lazy: heavy import, not needed when cache is warm

    model = whisper.load_model(cfg.whisper_model)
    result = model.transcribe(str(audio_path), word_timestamps=True)

    words: list[Word] = []
    for seg in result["segments"]:
        for w in seg.get("words", []):
            words.append(Word(word=w["word"].strip(), start=float(w["start"]), end=float(w["end"])))

    transcript = Transcript(text=result["text"].strip(), words=words)

    if cfg.cache:
        cache.write_text(
            json.dumps(
                {
                    "hash": digest,
                    "model": cfg.whisper_model,
                    "text": transcript.text,
                    "words": [w.__dict__ for w in words],
                },
                indent=2,
            ),
            encoding="utf-8",
        )
    return transcript
