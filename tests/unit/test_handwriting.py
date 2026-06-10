"""Unit tests for the rendering/handwriting math-markup layout engine.

Tests cover plain text, super/subscripts, and sqrt radicals.
All tests use a real TTF font (resolved by the ``font_path`` fixture in
conftest.py) but require no GPU, network, or video I/O.
"""
from __future__ import annotations

from explainer.rendering.handwriting import parse_line


def test_plain_text_produces_one_atom_per_character(font_path):
    line = parse_line("d = 5", font_path, 40)
    assert [a.char for a in line.atoms] == ["d", " ", "=", " ", "5"]
    assert line.width > 0


def test_subscript_and_superscript_are_smaller_and_offset(font_path):
    line = parse_line("x_2^3", font_path, 40)
    chars = {a.char: a for a in line.atoms}
    assert chars["2"].size < 40 and chars["3"].size < 40
    assert chars["2"].baseline > chars["x"].baseline   # subscript sits lower
    assert chars["3"].baseline < chars["x"].baseline   # superscript sits higher


def test_sqrt_creates_a_radical_over_its_radicand(font_path):
    line = parse_line("sqrt((4-1)^2)", font_path, 40)
    assert len(line.radicals) == 1
    radical = line.radicals[0]
    assert radical.x_end > radical.x_start    # overline spans left-to-right
    assert radical.content_atoms              # at least one atom under the bar
    assert any(a.kind == "sign" for a in line.atoms)  # the hand-drawn stroke exists


def test_nested_parentheses_in_sqrt_are_balanced_correctly(font_path):
    # The outer sqrt must consume the whole balanced expression; no inner
    # parenthesis should leak out as a second radical.
    line = parse_line("sqrt((x_2-x_1)^2 + (y_2-y_1)^2)", font_path, 40)
    assert len(line.radicals) == 1
    assert all(a.char != "" or a.kind == "sign" for a in line.atoms)
