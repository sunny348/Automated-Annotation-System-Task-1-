"""Stage 4 — Composite the slide, highlights, and handwriting into video frames.

Performance strategy: a *committed overlay* layer.
Once a write or circle animation finishes its motion, it is rasterised once
onto a persistent transparent RGBA image.  Subsequent frames just paste that
layer instead of re-drawing every completed glyph, so most frames only
process the handful of elements that are currently moving.

Frames are written to a temporary mp4 via OpenCV (mp4v codec); audio is
muxed in by :mod:`~explainer.stages.mux` in the following stage.

Geometry helpers (box scaling, image fitting) are provided by
:mod:`explainer.utils.geometry` so they can be used and tested independently.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw

from ..config import StyleConfig, VideoConfig
from ..core.question import Box
from ..rendering.handwriting import Line, draw_line, ensure_font, parse_line
from ..utils.geometry import fit_image, scale_box
from .layout import Layout
from .timeline import TimedEvent


@dataclass
class _Placed:
    """A write event paired with its parsed glyph line and canvas origin."""

    te: TimedEvent
    line: Line
    origin: Tuple[int, int]


class Renderer:
    """Renders all timed events onto the slide and writes a silent video file."""

    def __init__(self, video: VideoConfig, style: StyleConfig) -> None:
        self.video = video
        self.style = style
        ensure_font(style)  # download font on first run if needed

    # ------------------------------------------------------------------
    # Layout helpers
    # ------------------------------------------------------------------

    def _place_writes(self, writes: List[TimedEvent], area: Box) -> List[_Placed]:
        """Lay out each written line on its own row inside *area*.

        Lines that start with ``=`` are indented to align their equals-sign
        under the first line's ``=``, giving the solution a tidy column layout.
        """
        font_path = str(self.style.font_path)
        size = self.style.font_size
        line_h = int(size * self.style.line_spacing)
        x0, y0 = area[0] + int(size * 0.3), area[1] + int(size * 0.4)
        eq_indent = parse_line("d ", font_path, size).width  # align "=" continuation lines

        placed: List[_Placed] = []
        for row, te in enumerate(writes):
            text = te.event.text or ""
            line = parse_line(text, font_path, size)
            indent = eq_indent if text.lstrip().startswith("=") else 0.0
            origin = (int(x0 + indent), int(y0 + row * line_h))
            placed.append(_Placed(te=te, line=line, origin=origin))
        return placed

    # ------------------------------------------------------------------
    # Per-element drawing
    # ------------------------------------------------------------------

    def _draw_highlight(self, layer: Image.Image, box: Box, t: float, te: TimedEvent) -> None:
        d = ImageDraw.Draw(layer, "RGBA")
        p = self.style.highlight_pad
        rect = [box[0] - p, box[1] - p, box[2] + p, box[3] + p]
        # Gentle pulse so the highlight reads as "teacher is pointing here".
        phase = 0.5 + 0.5 * np.sin((t - te.start) * 6.0)
        alpha = int(self.style.highlight_alpha * (0.6 + 0.4 * phase))
        d.rounded_rectangle(rect, radius=p, fill=(*self.style.highlight_color, alpha))

    def _draw_circle(self, layer: Image.Image, box: Box, progress: float) -> None:
        d = ImageDraw.Draw(layer, "RGBA")
        p = self.style.highlight_pad
        rect = [box[0] - p, box[1] - p, box[2] + 2 * p, box[3] + p]
        sweep = int(380 * max(0.0, min(1.0, progress)))  # >360 for a hand-drawn overlap
        d.arc(rect, start=-20, end=-20 + sweep,
              fill=(*self.style.circle_color, 255), width=self.style.circle_width)

    # ------------------------------------------------------------------
    # Main render loop
    # ------------------------------------------------------------------

    def render(
        self,
        slide_path: Path,
        layout: Layout,
        timed: List[TimedEvent],
        duration: float,
        out_path: Path,
        progress_cb=None,
    ) -> Path:
        """Render all events to a silent mp4 at *out_path*.

        *progress_cb*, if provided, is called as ``progress_cb(frame, total)``
        once per second so callers can display a progress indicator.
        """
        slide = Image.open(slide_path).convert("RGB")
        base, s, off = fit_image(slide, self.video.width, self.video.height)

        q_box = scale_box(layout.question, s, off) if layout.question else None
        opt_boxes: Dict[str, Box] = {k: scale_box(v, s, off) for k, v in layout.options.items()}
        area = scale_box(layout.write_area, s, off)

        writes = [te for te in timed if te.event.type == "write"]
        placed = self._place_writes(writes, area)

        W, H = self.video.width, self.video.height
        committed = Image.new("RGBA", (W, H), (0, 0, 0, 0))  # persistent finished-ink layer
        done: set[int] = set()

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(out_path), fourcc, self.video.fps, (W, H))
        total = int(round(duration * self.video.fps))

        def target_box(target: str) -> Optional[Box]:
            if target == "question":
                return q_box
            if target.startswith("option:"):
                return opt_boxes.get(target.split(":", 1)[1])
            return None

        for f in range(total):
            t = f / self.video.fps

            # Promote any just-finished write / circle into the committed layer.
            for pl in placed:
                if id(pl.te) not in done and t >= pl.te.anim_end:
                    draw_line(ImageDraw.Draw(committed, "RGBA"), pl.line, pl.origin,
                              1.0, self.style, draw_pen=False)
                    done.add(id(pl.te))
            for te in timed:
                if te.event.type == "circle" and id(te) not in done and t >= te.anim_end:
                    box = target_box(te.event.target or "")
                    if box:
                        self._draw_circle(committed, box, 1.0)
                    done.add(id(te))

            frame = base.copy()
            frame.paste(committed, (0, 0), committed)

            dyn = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            # Transient highlights.
            for te in timed:
                if te.event.type == "highlight" and te.start <= t < te.end:
                    box = target_box(te.event.target or "")
                    if box:
                        self._draw_highlight(dyn, box, t, te)
            # In-progress handwriting.
            for pl in placed:
                if pl.te.start <= t < pl.te.anim_end:
                    progress = (t - pl.te.start) / max(1e-6, pl.te.anim_end - pl.te.start)
                    draw_line(ImageDraw.Draw(dyn, "RGBA"), pl.line, pl.origin,
                              progress, self.style, draw_pen=True)
            # Circle being swept.
            for te in timed:
                if te.event.type == "circle" and te.start <= t < te.anim_end:
                    box = target_box(te.event.target or "")
                    if box:
                        self._draw_circle(dyn, box,
                                          (t - te.start) / max(1e-6, te.anim_end - te.start))

            frame.paste(dyn, (0, 0), dyn)
            writer.write(cv2.cvtColor(np.array(frame), cv2.COLOR_RGB2BGR))

            if progress_cb and f % self.video.fps == 0:
                progress_cb(f, total)

        writer.release()
        return out_path
