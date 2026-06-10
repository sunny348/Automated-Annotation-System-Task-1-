# CLAUDE.md — Codebase Guide for AI Assistants

This file gives you (and future AI assistants) a fast, accurate mental model
of the codebase so you don't have to re-derive the same context every session.

---

## What this project does

**Explainer Video Generator** takes a quiz slide (PNG) and a teacher's audio
narration (MP3), and produces an MP4 where:

- The **question** and **options** are highlighted as the teacher mentions them.
- The **worked solution** is hand-written into the slide's blank space, synced
  character-by-character to the narration.
- Everything is data-driven: **no pixel coordinates or timestamps are
  hard-coded**. Regions are found by OCR; timings by fuzzy speech alignment.

---

## Package layout (canonical)

```
src/explainer/
├── __init__.py          Public API: build_video, load_pack, *Config
├── __main__.py          python -m explainer entry point
├── cli.py               argparse CLI (explainer build <pack> --out ...)
├── config.py            Frozen dataclasses: VideoConfig, StyleConfig, etc.
├── pipeline.py          6-stage orchestrator (build_video)
│
├── core/                ← IMPORT-LIGHT domain models (no ML/CV deps)
│   ├── __init__.py
│   ├── question.py      QuestionPack, Event, RegionOverrides, load_pack, Box
│   └── transcript.py    Word, Transcript
│
├── stages/              ← ONE MODULE PER PIPELINE STAGE
│   ├── __init__.py
│   ├── transcribe.py    Stage 1 — Whisper speech-to-text → Transcript
│   ├── align.py         Stage 2 — fuzzy anchor → Match windows
│   ├── timeline.py      Stage 3a — events + matches → List[TimedEvent]
│   ├── layout.py        Stage 3b — OCR + overrides → Layout (pixel boxes)
│   ├── render.py        Stage 4 — composite frames → silent mp4
│   ├── audio.py         Stage 5 — WPE dereverberation
│   └── mux.py           Stage 6 — ffmpeg video + audio → final mp4
│
├── rendering/           ← SELF-CONTAINED math drawing subsystem
│   ├── __init__.py
│   └── handwriting.py   parse_line, draw_line, ensure_font, Atom/Line/Radical
│
├── utils/               ← PURE HELPERS (stdlib + numpy + Pillow only)
│   ├── __init__.py
│   ├── cache.py         content_hash(), cache_path_for()
│   ├── ffmpeg.py        find_ffmpeg(), ensure_on_path(), decode_mono(), encode_wav()
│   └── geometry.py      union_boxes(), scale_box(), fit_image()
│
└── assets/fonts/
    └── PatrickHand-Regular.ttf   bundled handwriting font

tests/
├── conftest.py          font_path fixture + make_words() helper
└── unit/                ← ALL UNIT TESTS (no GPU/network/ffmpeg required)
    ├── test_align.py
    ├── test_handwriting.py
    ├── test_layout.py
    └── test_question_and_timeline.py

examples/                ← demo question packs
└── distance/

scripts/                 ← dev/maintenance utilities
└── make_diagram.py      regenerates docs/pipeline_diagram.png

docs/
├── pipeline_diagram.png
└── legacy/              archived original prototype
```

> **Only 5 modules live at the package top level** — `__init__.py`,
> `__main__.py`, `cli.py`, `config.py`, `pipeline.py`. These define the
> package surface and orchestrate the stages. Everything else belongs in a
> sub-package (`core/`, `stages/`, `rendering/`, `utils/`). Do not add a
> stage or helper module directly under `explainer/`.

---

## Import rules (enforced by design)

| Layer | May import from | Must NOT import |
|---|---|---|
| `utils/` | stdlib + numpy + Pillow | core/, stages/, rendering/, config |
| `core/` | stdlib only | stages/, rendering/, utils/, config |
| `stages/` | core/, config, utils/, stdlib, heavy ML libs | rendering/ (except render.py) |
| `rendering/` | config, utils/, stdlib, Pillow | stages/, core/ |
| `config.py` | utils/ffmpeg (find_ffmpeg only) | stages/, core/, rendering/ |
| `pipeline.py` | stages/, core/, config | — |
| `cli.py` | pipeline, config | stages/, core/ directly |

`core/` and `utils/` have **zero heavy dependencies** (no torch, no OpenCV, no
easyocr) so they can be imported safely in any environment, including CI without
a GPU.

---

## The 6-stage pipeline

```
audio.mp3  ──►  [1] transcribe  ──►  Transcript (word timestamps)
                                           │
solution.json ──►  [2] align    ──►  List[Match]   (one per event)
                                           │
                     [3a] timeline ──►  List[TimedEvent]
slide.png  ──►  [3b] layout    ──►  Layout (pixel boxes)
                                           │
                     [4] render  ──►  silent.mp4
audio.mp3  ──►  [5] audio      ──►  clean.wav  (WPE dereverb)
                                           │
                     [6] mux    ──►  distance.mp4  ✓
```

Each stage is independently importable for testing. `pipeline.build_video`
wires them together and prints progress to stdout.

---

## Key design decisions

### 1. Anchor-based timing (align.py)
Every event in `solution.json` names an `anchor` phrase the teacher says.
`best_window()` fuzzy-matches it against the Whisper transcript with
`difflib.SequenceMatcher`, trying window sizes `n-1, n, n+1, n+2` tokens.
`align_events()` is **strictly monotonic** — it never searches backwards,
so a phrase like "5 units" that appears in both an option and the final
answer correctly maps to the first and second occurrence respectively.

### 2. Committed overlay (render.py)
Once a write or circle finishes animating it is rasterised **once** onto a
persistent `committed` RGBA layer.  Only elements currently in motion are
re-drawn per frame.  This keeps render time roughly O(concurrent animations)
rather than O(total elements).

### 3. Geometric math rendering (rendering/handwriting.py)
`sqrt()`, `^` (superscript), `_` (subscript) are drawn **geometrically** via
vector strokes, not from font glyphs.  This means the handwriting TTF only
needs to provide plain Latin/digit glyphs; math symbols never need to be
present in the font file.

### 4. Block-wise WPE dereverberation (stages/audio.py)
WPE's memory is O(freq × taps × frames).  To keep peak usage ~150 MB on
long clips, audio is split into overlapping `block_seconds`-long chunks,
processed independently, then stitched with a linear crossfade.

### 5. Aggressive caching
- Whisper output → `<audio>.transcript.json` (keyed by content SHA-1 + model)
- easyocr output → `<slide>.ocr.json`
Both caches are stored beside their source asset and checked before running
any heavy computation.

---

## Configuration system

All settings live in frozen dataclasses in `config.py`:

```python
AppConfig
├── VideoConfig    width, height, fps, crf
├── StyleConfig    pen_color, font_size, highlight_color, …
├── TranscriptConfig  whisper_model, cache
└── DereverbConfig    enabled, taps, block_seconds, …
```

`AppConfig` is fully immutable (`frozen=True`).  Override fields with
`dataclasses.replace()`:

```python
from dataclasses import replace
from explainer.config import AppConfig, VideoConfig

cfg = AppConfig()
cfg = replace(cfg, video=replace(cfg.video, width=3840, height=2160))
```

The `ffmpeg` field on `AppConfig` is resolved at construction time via
`_default_ffmpeg()`: checks `EXPLAINER_FFMPEG` env var → PATH → Windows
install locations.

---

## Adding a new pipeline stage

1. Create `src/explainer/stages/my_stage.py`.
2. Import what you need from `..core.*` and `..config`.
3. Write a pure function (or small class) — no global state.
4. Wire it into `pipeline.py` at the correct step.
5. Add a `tests/unit/test_my_stage.py` with synthetic fixtures.
6. Export from `src/explainer/stages/__init__.py`.

---

## Adding a new question pack

```
questions/
└── my_question/
    ├── slide.png          the quiz/PPT slide
    ├── audio.mp3          teacher's narration
    └── solution.json      events + optional region overrides
```

`solution.json` schema:

```json
{
  "title": "My Question",
  "slide": "slide.png",
  "audio": "audio.mp3",
  "answer_option": "B",
  "regions": {
    "write_area": [x1, y1, x2, y2]
  },
  "events": [
    {"type": "highlight", "target": "option:A", "anchor": "phrase teacher says"},
    {"type": "write",     "anchor": "phrase",   "text": "d = sqrt((x_2-x_1)^2)"},
    {"type": "circle",    "target": "option:B", "anchor": "final phrase"}
  ]
}
```

Run: `python run.py build examples/my_question --out output/my_question.mp4`

---

## Running tests

```bash
# All unit tests (no GPU / network required)
pytest

# Specific module
pytest tests/unit/test_align.py -v

# With coverage
pytest --cov=src/explainer --cov-report=term-missing
```

The `font_path` fixture in `conftest.py` checks the bundled
`assets/fonts/PatrickHand-Regular.ttf` first, then common system fonts.
Handwriting tests are **skipped** (not failed) if no font is found.

---

## External dependencies

| Package | Stage | Why |
|---|---|---|
| `openai-whisper` | 1 transcribe | Word-timed ASR |
| `easyocr` | 3b layout | OCR for question/option boxes |
| `opencv-python` | 4 render | VideoWriter (frame → mp4) |
| `Pillow` | 4 render | Drawing highlights, text, compositing |
| `numpy` | 4 render | Frame array ↔ OpenCV conversion |
| `nara_wpe` | 5 audio | WPE dereverberation |
| `requests` | rendering | Font auto-download |
| `ffmpeg` (system) | 1, 5, 6 | Audio decode/encode; final mux |

Dev only: `pytest`.

---

## Windows-specific notes

- `easyocr` uses block glyphs in its progress bar that crash the Windows
  cp1252 console → `verbose=False` is always passed.
- `PYTHONIOENCODING=utf-8` is set before importing easyocr.
- `ffmpeg` is searched in `EXPLAINER_FFMPEG` env var and common install
  paths; set the env var if `ffmpeg` is not on PATH.
- Fonts default to `PatrickHand-Regular.ttf` in `assets/fonts/`.
  On first run the font is downloaded from Google Fonts if missing.

---

## Memory locations

Project memories are stored at:
`C:\Users\SanpreetSingh\.claude\projects\d--explainer-video-generator-explainer-video-generator\memory\`
