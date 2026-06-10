"""Command-line entry point.

    python -m explainer build questions/distance --out output/distance.mp4
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from .config import AppConfig, TranscriptConfig, VideoConfig
from .pipeline import build_video


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="explainer", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="render an explainer video from a question pack")
    b.add_argument("pack", help="path to a question-pack folder (with solution.json)")
    b.add_argument("--out", "-o", default=None, help="output mp4 (default: output/<pack>.mp4)")
    b.add_argument("--model", default=None, help="whisper model (tiny/base/small/medium/large)")
    b.add_argument("--width", type=int, default=None, help="output width in px")
    b.add_argument("--height", type=int, default=None, help="output height in px")
    b.add_argument("--fps", type=int, default=None, help="frames per second")
    b.add_argument("--ffmpeg", default=None, help="path to the ffmpeg binary")
    b.add_argument("--no-dereverb", action="store_true", help="skip WPE echo/reverb cleanup")
    b.add_argument("--dereverb-taps", type=int, default=None,
                   help="WPE filter length; higher removes more reverb (default 40)")

    args = parser.parse_args(argv)

    if args.command == "build":
        cfg = AppConfig()
        if args.model:
            cfg = replace(cfg, transcript=replace(cfg.transcript, whisper_model=args.model))
        vid_overrides = {k: v for k, v in
                         {"width": args.width, "height": args.height, "fps": args.fps}.items()
                         if v is not None}
        if vid_overrides:
            cfg = replace(cfg, video=replace(cfg.video, **vid_overrides))
        if args.ffmpeg:
            cfg = replace(cfg, ffmpeg=args.ffmpeg)
        dr_overrides = {}
        if args.no_dereverb:
            dr_overrides["enabled"] = False
        if args.dereverb_taps is not None:
            dr_overrides["taps"] = args.dereverb_taps
        if dr_overrides:
            cfg = replace(cfg, dereverb=replace(cfg.dereverb, **dr_overrides))

        out = args.out or f"output/{Path(args.pack).name}.mp4"
        build_video(args.pack, out, cfg=cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
