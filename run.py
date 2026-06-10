#!/usr/bin/env python
"""Convenience launcher so you can run the tool without installing it.

    python run.py build examples/distance --out output/distance.mp4

(Equivalent to ``python -m explainer …`` once the package is installed with
``pip install -e .``.)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from explainer.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
