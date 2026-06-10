"""Hand-drawn math markup: layout engine and progressive reveal.

Two responsibilities
--------------------
1. **Math layout.** A line such as ``"d = sqrt((4-1)^2 + (6-2)^2)"`` is
   parsed into positioned *atoms* (individual glyphs).  ``sqrt(...)`` becomes
   a hand-drawn radical sign (vector strokes + a growing overline); ``a^2``
   becomes a raised glyph; ``x_1`` a lowered one.  Because the radical and
   exponents are drawn geometrically, the result never depends on the
   handwriting font shipping a ``√`` or ``²`` glyph.

2. **Progressive reveal.** Given a ``progress`` value in ``[0, 1]``, the line
   is drawn up to that fraction of its atoms with a small baseline wobble and
   a moving "pen-tip" ink dot, so it looks written rather than typed.

Markup syntax
-------------
``sqrt(expr)``   Radical sign + overline over balanced parentheses.
``a^b``, ``a^{bc}``   Superscript (raised, 62 % size).
``a_b``, ``a_{bc}``   Subscript (lowered, 62 % size).
All other characters are rendered at full size in the handwriting font.

The handwriting TTF is downloaded from Google Fonts on first use if missing
(see :func:`ensure_font`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import ImageDraw, ImageFont

from ..config import StyleConfig

# ---------------------------------------------------------------------------
# Font management
# ---------------------------------------------------------------------------

def ensure_font(style: StyleConfig) -> Path:
    """Return a usable handwriting-font path, downloading it once if needed.

    Falls back to a common system font (Segoe UI, Arial, DejaVu) if the
    download fails, so the pipeline keeps working offline.
    """
    if style.font_path.exists():
        return style.font_path
    style.font_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import requests

        print(f"[handwriting] downloading font → {style.font_path.name}")
        resp = requests.get(style.font_url, timeout=60)
        resp.raise_for_status()
        style.font_path.write_bytes(resp.content)
        return style.font_path
    except Exception as exc:
        print(f"[handwriting] font download failed ({exc}); falling back to a system font")
        for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
            try:
                ImageFont.truetype(name, 24)
                return Path(name)
            except OSError:
                continue
        raise RuntimeError("no usable font found — install PatrickHand-Regular.ttf or any TTF")


@lru_cache(maxsize=64)
def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------------------
# Atom model
# ---------------------------------------------------------------------------

# Scale and offset constants for super/subscripts.
SUP_SCALE = 0.62   # superscript glyph size relative to base
SUB_SCALE = 0.62   # subscript glyph size relative to base
SUP_RISE  = 0.45   # × base size — how far above baseline a superscript sits
SUB_DROP  = 0.22   # × base size — how far below baseline a subscript sits


@dataclass
class Atom:
    """One revealable mark: a text glyph or a radical sign stroke."""

    kind: str                  # "char" | "sign"
    x: float                   # left edge in line-local coordinates
    baseline: float            # text baseline y in line-local coordinates
    size: int                  # font px size for this atom
    char: str = ""             # glyph character (kind == "char")
    points: List[Tuple[float, float]] = field(default_factory=list)  # stroke (kind == "sign")
    right: float = 0.0         # right edge; pen advances here after this atom


@dataclass
class Radical:
    """An overline that grows to cover a sqrt radicand as it is revealed."""

    top_y: float
    x_start: float
    x_end: float
    content_atoms: List[int]   # indices into Line.atoms revealed under this bar


@dataclass
class Line:
    """A fully laid-out text line ready for progressive drawing."""

    atoms: List[Atom]
    radicals: List[Radical]
    width: float
    height: float


# ---------------------------------------------------------------------------
# Layout engine
# ---------------------------------------------------------------------------

def _char_width(font_path: str, ch: str, size: int) -> float:
    return _font(font_path, size).getlength(ch)


def parse_line(text: str, font_path: str, base_size: int) -> Line:
    """Parse *text* (with sqrt/^/_ markup) into a positioned :class:`Line`.

    The parser is recursive for nested expressions inside ``sqrt(...)``.
    All coordinates are line-local (origin at top-left of the line).
    """
    atoms: List[Atom] = []
    radicals: List[Radical] = []
    baseline = float(base_size)   # baseline sits one em below the top of the line
    x = 0.0
    i = 0
    n = len(text)

    def emit_char(ch: str, size: int, dy: float) -> None:
        nonlocal x
        w = _char_width(font_path, ch, size)
        atoms.append(Atom("char", x, baseline + dy, size, char=ch, right=x + w))
        x += w

    while i < n:
        # ---- radical: sqrt( ... ) with balanced-paren radicand ---------------
        if text.startswith("sqrt(", i):
            depth = 0
            j = i + 4  # points at the opening '('
            for k in range(i + 4, n):
                if text[k] == "(":
                    depth += 1
                elif text[k] == ")":
                    depth -= 1
                    if depth == 0:
                        j = k
                        break
            inner = text[i + 5 : j]
            sign_w = base_size * 0.55
            top_y = baseline - base_size * 0.92
            # Hand-drawn radical: small dip, then rises to bar height.
            pts = [
                (x,                     baseline - base_size * 0.30),
                (x + sign_w * 0.30,     baseline - base_size * 0.05),
                (x + sign_w * 0.55,     baseline + base_size * 0.08),
                (x + sign_w,            top_y),
            ]
            atoms.append(Atom("sign", x, baseline, base_size, points=pts, right=x + sign_w))
            x += sign_w
            x_start = atoms[-1].right
            content_start = len(atoms)
            sub = parse_line(inner, font_path, base_size)
            for a in sub.atoms:
                a.x += x
                a.right += x
                a.baseline = baseline + (a.baseline - base_size)  # preserve relative offset
                atoms.append(a)
            for r in sub.radicals:
                radicals.append(Radical(
                    r.top_y,
                    r.x_start + x, r.x_end + x,
                    [idx + content_start for idx in r.content_atoms],
                ))
            x += sub.width
            radicals.append(Radical(top_y, x_start, x, list(range(content_start, len(atoms)))))
            i = j + 1
            continue

        ch = text[i]
        # ---- super/subscript: ^x ^{...} _x _{...} ---------------------------
        if ch in "^_" and i + 1 < n:
            scale = SUP_SCALE if ch == "^" else SUB_SCALE
            dy = -base_size * SUP_RISE if ch == "^" else base_size * SUB_DROP
            size = max(8, int(base_size * scale))
            if text[i + 1] == "{":
                end = text.index("}", i + 2)
                group = text[i + 2 : end]
                i = end + 1
            else:
                group = text[i + 1]
                i += 2
            for g in group:
                emit_char(g, size, dy)
            continue

        emit_char(ch, base_size, 0.0)
        i += 1

    return Line(atoms=atoms, radicals=radicals, width=x, height=base_size * 1.4)


# ---------------------------------------------------------------------------
# Drawing engine
# ---------------------------------------------------------------------------

def _jitter(seed: int, amount: int) -> float:
    """Deterministic small vertical wobble — stable across frames, looks hand-drawn."""
    return (math.sin(seed * 12.9898) * 43758.5453 % 1.0 - 0.5) * 2 * amount


def draw_line(
    draw: ImageDraw.ImageDraw,
    line: Line,
    origin: Tuple[int, int],
    progress: float,
    style: StyleConfig,
    draw_pen: bool = True,
) -> Optional[Tuple[float, float]]:
    """Draw *line* at *origin* revealed up to *progress* (0..1).

    Returns the (x, y) position of the moving pen tip while the line is being
    written, or ``None`` once fully drawn (so the caller can skip the ink dot).

    *origin* is the top-left corner of the line box.
    """
    ox, oy = origin
    color = style.pen_color
    n = len(line.atoms)
    if n == 0:
        return None
    show = max(0, min(n, int(round(progress * n))))
    pen: Optional[Tuple[float, float]] = None

    for idx in range(show):
        a = line.atoms[idx]
        jy = _jitter(idx, style.jitter_px)
        if a.kind == "char":
            f = _font(str(style.font_path), a.size)
            draw.text((ox + a.x, oy + a.baseline - a.size + jy), a.char, font=f, fill=color)
        else:  # radical sign stroke
            pts = [(ox + px, oy + py + jy) for px, py in a.points]
            draw.line(pts, fill=color, width=max(2, a.size // 18), joint="curve")
        pen = (ox + a.right, oy + a.baseline)

    # Grow overlines to match how much of each radicand has been revealed.
    for r in line.radicals:
        revealed = [i for i in r.content_atoms if i < show]
        if not revealed and not _sign_shown(line, r, show):
            continue
        x_to = max((line.atoms[i].right for i in revealed), default=r.x_start)
        x_to = max(x_to, r.x_start + 4)
        if show >= max(r.content_atoms, default=-1) + 1 and r.content_atoms:
            x_to = r.x_end
        draw.line(
            [(ox + r.x_start, oy + r.top_y), (ox + min(x_to, r.x_end), oy + r.top_y)],
            fill=color,
            width=max(2, style.font_size // 18),
        )

    if draw_pen and show < n and pen is not None:
        r = style.pen_tip_radius
        draw.ellipse([pen[0] - r, pen[1] - r, pen[0] + r, pen[1] + r], fill=color)
    return pen if show < n else None


def _sign_shown(line: Line, radical: Radical, show: int) -> bool:
    """Return True if the radical's sign stroke atom has already been revealed."""
    first = min(radical.content_atoms, default=0)
    return show >= first  # sign atom sits immediately before the content atoms
