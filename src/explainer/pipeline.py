"""Pipeline orchestrator — wires every stage into one ``build_video`` call.

    pack → transcribe → align/timeline → layout → render → dereverb → mux → mp4

Each stage lives in :mod:`explainer.stages` and is independently importable
and testable; this file just wires them in order and reports progress to
stdout.

Typical usage::

    from explainer import build_video
    build_video("questions/distance", "output/distance.mp4")
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Optional

from PIL import Image

from .config import AppConfig
from .core.question import QuestionPack, load_pack
from .stages.audio import dereverb
from .stages.layout import resolve_layout
from .stages.mux import mux
from .stages.render import Renderer
from .stages.timeline import build_timeline
from .stages.transcribe import transcribe


def build_video(
    pack_path: str | Path,
    out_path: str | Path,
    cfg: Optional[AppConfig] = None,
    tail: float = 1.5,
) -> Path:
    """Build an explainer MP4 from a question pack folder.

    Args:
        pack_path:  Path to a question-pack folder containing ``solution.json``,
                    a slide image, and a narration audio file.
        out_path:   Destination ``.mp4`` path.
        cfg:        Full pipeline config.  Defaults to :class:`~explainer.config.AppConfig`
                    with all defaults.
        tail:       Extra seconds appended after the last event so the final
                    written answer is visible before the video ends.  The mux
                    step trims the result to the audio length.

    Returns:
        The resolved path to the output mp4.
    """
    cfg = cfg or AppConfig()
    pack: QuestionPack = load_pack(pack_path)
    out_path = Path(out_path)

    print(f"[1/6] transcribing {pack.audio_path.name} (whisper:{cfg.transcript.whisper_model}) …")
    transcript = transcribe(pack.audio_path, cfg.transcript, ffmpeg=cfg.ffmpeg)
    duration = transcript.duration + tail
    print(f"      {len(transcript.words)} words, narration {transcript.duration:.1f}s")

    print("[2/6] aligning events to narration …")
    timed = build_timeline(pack, transcript, duration, cfg.style)
    for te in timed:
        tgt = te.event.target or (te.event.text or "")[:28]
        print(f"      {te.start:6.2f}s  {te.event.type:9s} {tgt!r:32s} (match {te.score:.2f})")

    print("[3/6] resolving slide layout (OCR + overrides) …")
    with Image.open(pack.slide_path) as im:
        size = im.size
    labels = [e.target.split(":", 1)[1] for e in pack.events
              if e.target and e.target.startswith("option:")]
    layout = resolve_layout(pack.slide_path, size, pack.regions, option_labels=labels)
    print(f"      question={layout.question} options={list(layout.options)} write_area={layout.write_area}")

    print(f"[4/6] rendering {duration:.1f}s @ {cfg.video.fps}fps {cfg.video.width}x{cfg.video.height} …")
    renderer = Renderer(cfg.video, cfg.style)
    with tempfile.TemporaryDirectory() as tmp:
        temp_video = Path(tmp) / "silent.mp4"
        renderer.render(
            pack.slide_path, layout, timed, duration, temp_video,
            progress_cb=lambda f, n: print(f"      frame {f}/{n}", end="\r"),
        )
        print()

        audio_for_mux = pack.audio_path
        if cfg.dereverb.enabled:
            print(f"[5/6] dereverberating narration (WPE, taps={cfg.dereverb.taps}) …")
            audio_for_mux = dereverb(pack.audio_path, Path(tmp) / "clean.wav",
                                     cfg.ffmpeg, cfg.dereverb)
        else:
            print("[5/6] dereverb disabled; using original narration")

        print("[6/6] muxing audio …")
        mux(temp_video, audio_for_mux, out_path, cfg.ffmpeg, cfg.video)

    print(f"done → {out_path}")
    return out_path
