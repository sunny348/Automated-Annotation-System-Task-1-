"""Rendering subsystem — hand-drawn math markup and progressive reveal.

This sub-package is separate from :mod:`explainer.stages` because the math
layout logic (:mod:`.handwriting`) is self-contained and testable without any
video I/O; keeping it isolated makes unit-testing straightforward.

Typical import::

    from explainer.rendering.handwriting import parse_line, draw_line
"""
from .handwriting import Atom, Line, Radical, draw_line, ensure_font, parse_line

__all__ = [
    "Atom",
    "draw_line",
    "ensure_font",
    "Line",
    "parse_line",
    "Radical",
]
