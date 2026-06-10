#!/usr/bin/env python
"""Launch the web frontend without installing the package.

    python run_web.py

Then open http://127.0.0.1:5000 in your browser.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "web"))

from app import app  # noqa: E402

if __name__ == "__main__":
    print("Explainer web UI → http://127.0.0.1:5000  (Ctrl+C to stop)")
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
