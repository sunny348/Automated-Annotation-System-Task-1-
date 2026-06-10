# Explainer Video Generator

> **Given a quiz/PPT slide + a teacher's audio narration, produce a high-quality MP4 where
> the question and options are highlighted as the narrator refers to them, and the worked
> solution is hand-written into the slide's blank space, synced to the speech.**

Fully **data-driven**: the code never hard-codes a timestamp, a pixel coordinate, or a formula.
Drop in any slide + audio + a small `solution.json` and it produces a new video — no code changes.

---

## Demo

Reference example shipped in `examples/distance/`:

> *"Find the distance between the points A(1, 2) and (4, 6)"*
> Options: (A) 3  (B) 4  **(C) 5**  (D) 6 units

The narrator solves it step-by-step using the distance formula; the pipeline highlights each
option as it is mentioned, hand-writes every step of the working, and circles option C in red
at the end — all synced to the real narration without a single hard-coded timestamp.

---

## Table of Contents

1. [How it works](#how-it-works)
2. [Pipeline stages](#pipeline-stages)
3. [Project structure](#project-structure)
4. [Quick start](#quick-start)
5. [Running the project](#running-the-project)
6. [CLI reference](#cli-reference)
7. [Authoring a question pack](#authoring-a-question-pack)
8. [Configuration reference](#configuration-reference)
9. [Audio cleanup](#audio-cleanup)
10. [Tests](#tests)
11. [Dependencies](#dependencies)
12. [Design decisions](#design-decisions)

---

## How it works

The narration itself carries the timing. Every visual event in `solution.json` names a short
**anchor phrase** — something the teacher actually says around that moment (e.g. `"under root 25"`).

![Pipeline diagram](docs/pipeline_diagram.png)

Whisper transcribes the audio with **word-level timestamps**. The aligner fuzzy-matches each anchor
to the closest real word in the transcript — monotonically, so a phrase that recurs (like *"5 units"*)
always resolves to the correct occurrence. The result is an exact timestamp for every drawing event,
with zero manual work.

---

## Pipeline stages

### Stage 1 — Transcribe [`transcribe.py`]

- Uses **OpenAI Whisper** (`base` model by default) with `word_timestamps=True`.
- Returns a flat list of `Word(word, start, end)` objects covering the full narration.
- Results are **content-hash cached** next to the audio (`audio.mp3.transcript.json`), so
  re-running the pipeline while tweaking `solution.json` is instant and offline.

### Stage 2 — Align [`align.py`]

- For each event anchor (e.g. `"under root 9 plus 16"`) the aligner finds the best matching
  window of transcript words using `difflib.SequenceMatcher`.
- Matching is **fuzzy** (tolerates minor transcription errors) and **monotonic** (each anchor's
  search starts just past the previous match), so you never need to worry about identical phrases.
- Returns a `Match(start, end, score)` per event; score 0→1, typically ≥ 0.85.

### Stage 3 — Timeline & Layout [`timeline.py`, `layout.py`]

**Timeline:** Converts matches into `TimedEvent` objects with absolute start/end/animation times.
Each `write` event's duration is computed from the text length and the configured writing speed
(`chars_per_second`), so longer lines write more slowly and don't abruptly cut off.

**Layout:** Uses **easyocr** to read the slide's question text and option labels, then groups
bounding boxes into `question`, `option:A`…`option:D`, and `write_area` (the blank space).
OCR results are cached. If OCR fails or you want pixel-perfect control, add a `regions` block to
`solution.json` with manual coordinates.

### Stage 4 — Render [`render.py`, `handwriting.py`]

Produces every frame (default 1920×1080 @ 30 fps) by compositing:

1. **The slide** — scaled to fit, centred.
2. **Highlight overlays** — semi-transparent yellow boxes over the active question/option.
3. **Hand-written solution steps** — progressive reveal synced to real timestamps.

#### How hand-writing looks hand-written [`handwriting.py`]

The renderer doesn't rely on the TTF font having `√` or `²` glyphs. It parses a tiny
**math markup** and draws everything geometrically:

| Markup | What is drawn |
|--------|---------------|
| `sqrt(...)` | Vector radical sign strokes + an overline that **grows** over the radicand |
| `x^2`, `(...)^{n}` | Raised, scaled **superscript** glyphs |
| `x_1`, `x_{12}` | Lowered, scaled **subscript** glyphs |
| plain text | Rendered character-by-character in the handwriting font |

Each line is **revealed character-by-character** with:
- A small deterministic **baseline wobble** (`jitter_px`) per character, giving the natural unevenness of handwriting.
- A moving **pen-tip ink dot** that tracks the rightmost written character, so it reads as writing rather than typing.
- **Radical overlines** grow in real-time as their radicand is written in.

Font: [Patrick Hand](https://fonts.google.com/specimen/PatrickHand) (downloaded once on first run, stored in `src/explainer/assets/fonts/`).

### Stage 5 — Audio cleanup [`audio.py`]

Classroom recordings often carry room reverb ("echo"). Two strategies, in priority order:

1. **Pre-cleaned narration** (`narration` key in `solution.json`) — if a cleaned audio file is
   provided (e.g. processed by an external tool such as voice.ai), it is used directly and no
   local processing runs. This is the recommended path.

2. **WPE dereverberation** (built-in fallback) — if no `narration` is specified and
   `dereverb.enabled = True` in config, **Weighted Prediction Error** (via `nara_wpe`) is applied.
   The signal is processed in overlapping blocks with a linear crossfade to keep peak memory
   under ~150 MB even on low-RAM machines.

### Stage 6 — Mux [`mux.py`]

Combines the silent rendered video with the (optionally cleaned) narration audio using **ffmpeg**:
- Video: `libx264`, CRF 18 (visually lossless), trimmed to the narration length.
- Audio: `aac`, 192 kbps.
- Output: a standard H.264 + AAC `.mp4`.

---

## Sub-system diagrams

| Diagram | What it shows |
|---------|---------------|
| ![render](docs/diag_render.png) | Stage 4 — per-frame layer compositing and the write / highlight / circle element lifecycle state machine |
| ![handwriting](docs/diag_handwriting.png) | `handwriting.py` — recursive math markup parser (`sqrt`, `^`, `_`) and the progressive atom-by-atom reveal engine |
| ![audio](docs/diag_audio.png) | Stage 5 — block-wise WPE dereverberation: overlapping blocks, per-block STFT → filter → iSTFT pipeline, and crossfade stitching |
| ![align](docs/diag_align.png) | Stage 2 — fuzzy monotonic anchor matching: sliding window search and cursor advancement that prevents re-matching repeated phrases |
| ![layout](docs/diag_layout.png) | Stage 3b — OCR region detection: conditional OCR skip, option/question box detection, write-area geometry |

Regenerate any diagram with:
```bash
python make_diagrams.py   # all five sub-system diagrams → docs/
python scripts/make_diagram.py  # top-level pipeline diagram → docs/
```

---

## Project structure

```
explainer_video_generator/
│
├── run.py                          # no-install launcher
├── pyproject.toml                  # package metadata + entry points
├── requirements.txt                # pip dependencies
├── requirements-dev.txt            # dev dependencies (pytest, coverage)
├── CLAUDE.md                       # AI-assistant codebase guide
│
├── src/explainer/                  # the pipeline package
│   ├── __init__.py                 # public API: build_video, load_pack, *Config
│   ├── __main__.py                 # enables `python -m explainer`
│   ├── cli.py                      # argument parsing + AppConfig assembly
│   ├── pipeline.py                 # orchestrator: wires all 6 stages
│   ├── config.py                   # all tunables (typed dataclasses, no magic constants)
│   │
│   ├── core/                       # import-light domain models (no ML deps)
│   │   ├── question.py             # QuestionPack, Event, RegionOverrides, load_pack
│   │   └── transcript.py           # Word, Transcript
│   │
│   ├── stages/                     # one module per pipeline stage
│   │   ├── transcribe.py           # Stage 1: Whisper → word-timed transcript
│   │   ├── align.py                # Stage 2: fuzzy monotonic anchor matching
│   │   ├── timeline.py             # Stage 3a: events → timed drawing schedule
│   │   ├── layout.py               # Stage 3b: OCR → question/option/write-area boxes
│   │   ├── render.py               # Stage 4: composites all layers → video frames
│   │   ├── audio.py                # Stage 5: WPE block-wise dereverberation
│   │   └── mux.py                  # Stage 6: ffmpeg video+audio → final MP4
│   │
│   ├── rendering/                  # self-contained math drawing subsystem
│   │   └── handwriting.py          # parse_line, draw_line, ensure_font
│   │
│   ├── utils/                      # pure utility helpers (stdlib + numpy + Pillow only)
│   │   ├── cache.py                # content_hash, cache_path_for
│   │   ├── ffmpeg.py               # find_ffmpeg, decode_mono, encode_wav
│   │   └── geometry.py             # union_boxes, scale_box, fit_image
│   │
│   └── assets/fonts/
│       └── PatrickHand-Regular.ttf # handwriting font (auto-downloaded on first run)
│
├── examples/
│   └── distance/                   # reference question pack
│       ├── slide.png               # the quiz slide
│       ├── audio.mp3               # original narration
│       ├── audio_clean_voiceai.mp3 # echo-removed narration (voice.ai)
│       ├── solution.json           # the only file you author per question
│       ├── audio.mp3.transcript.json   # cached Whisper transcript
│       └── slide.png.ocr.json          # cached OCR layout
│
├── tests/
│   ├── conftest.py                 # shared fixtures (synthetic transcripts etc.)
│   └── unit/                       # all unit tests (no GPU / network / ffmpeg needed)
│       ├── test_align.py           # fuzzy + monotonic alignment edge cases
│       ├── test_handwriting.py     # math markup parser (sqrt, super/subscripts)
│       ├── test_layout.py          # OCR box grouping logic
│       └── test_question_and_timeline.py  # pack loading + timing
│
├── scripts/
│   └── make_diagram.py             # regenerates docs/pipeline_diagram.png
│
└── docs/
    ├── pipeline_diagram.png        # architecture diagram
    └── legacy/                     # original prototype, kept for reference
```

---

## Quick start

```bash
# Python 3.10+ required
git clone <repo-url>
cd Assignment

# 1. Create and activate virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Point to ffmpeg (two options):
#    Option A – set an env var (recommended):
set EXPLAINER_FFMPEG=C:\path\to\ffmpeg.exe
#    Option B – add ffmpeg\bin to PATH (then no flag needed)

# 4. Build the demo video
python run.py build examples/distance --out output/distance.mp4
```

First run downloads:
- The Whisper model (~74 MB for `base`)
- The easyocr models (~100 MB)
- The Patrick Hand font (~50 KB)

**Subsequent runs are fast** — transcript, OCR, and font are all cached.

---

## Running the project

### Build a video

```bash
# Minimum — uses cached transcript + OCR, voice.ai audio (set in solution.json)
python run.py build examples/distance --out output/distance.mp4

# Explicit ffmpeg path (if not on PATH or EXPLAINER_FFMPEG not set)
python run.py build examples/distance --out output/distance.mp4 \
    --ffmpeg "C:\path\to\ffmpeg.exe"

# Higher resolution
python run.py build examples/distance --out output/distance_4k.mp4 \
    --width 3840 --height 2160 --fps 60

# Use a more accurate (but slower) Whisper model
python run.py build examples/distance --out output/distance.mp4 \
    --model small

# Skip echo removal (useful during iteration)
python run.py build examples/distance --out output/distance.mp4 \
    --no-dereverb

# Increase WPE echo-removal strength (if no pre-cleaned narration)
python run.py build examples/distance --out output/distance.mp4 \
    --no-dereverb --dereverb-taps 64
```

### What the output looks like during a run

```
[1/6] transcribing audio.mp3 (whisper:base) …
      165 words, narration 69.8s
[2/6] aligning events to narration …
        2.16s  highlight 'question'                       (match 1.00)
        8.32s  highlight 'option:A'                       (match 1.00)
       10.10s  highlight 'option:B'                       (match 1.00)
       14.04s  write     'd = sqrt((x_2-x_1)^2 + ...'    (match 1.00)
       46.52s  write     '= sqrt(3^2 + 4^2)'              (match 1.00)
       65.40s  circle    'option:C'                       (match 1.00)
[3/6] resolving slide layout (OCR + overrides) …
      question=(56,135,1864,237) options=['A','B','C','D'] write_area=(1080,300,2600,1430)
[4/6] rendering 71.3s @ 30fps 1920x1080 …
      frame 2100/2139
[5/6] using pre-cleaned narration (audio_clean_voiceai.mp3); WPE skipped
[6/6] muxing audio …
done → output\distance.mp4
```

### Run the tests

```bash
pytest                        # all 15 tests, no GPU / network needed
pytest -v                     # verbose
pytest tests/unit/test_align.py  # one module
```

---

## CLI reference

```
python run.py build <pack> [options]
```

| Option | Default | Description |
|--------|---------|-------------|
| `<pack>` | — | Path to a question pack folder (must contain `solution.json`) |
| `--out FILE` | `output/<name>.mp4` | Output video path |
| `--model` | `base` | Whisper model: `tiny` / `base` / `small` / `medium` / `large` |
| `--width W` | `1920` | Output video width in pixels |
| `--height H` | `1080` | Output video height in pixels |
| `--fps N` | `30` | Frames per second |
| `--ffmpeg PATH` | auto-detected | Path to the `ffmpeg` binary |
| `--no-dereverb` | — | Skip WPE echo-removal (ignored if `narration` is set in `solution.json`) |
| `--dereverb-taps N` | `50` | WPE filter length — higher = stronger echo removal (more compute) |

---

## Authoring a question pack

Create a folder `examples/<name>/` with three files:

```
examples/<name>/
├── slide.png        # the quiz or PPT slide (any resolution)
├── audio.mp3        # the teacher's narration (mp3, m4a, wav, etc.)
└── solution.json    # ← the only file you write
```

### `solution.json` schema

```json
{
  "title": "Human-readable title",
  "slide": "slide.png",
  "audio": "audio.mp3",
  "narration": "audio_clean.mp3",   // optional: pre-cleaned audio, skips WPE
  "answer_option": "C",             // optional: which option is correct

  "regions": {                      // optional: override OCR detection
    "question":   [x1, y1, x2, y2],
    "options": {
      "A": [x1, y1, x2, y2],
      "C": [x1, y1, x2, y2]
    },
    "write_area": [x1, y1, x2, y2]  // where the handwriting goes (slide pixels)
  },

  "events": [
    {
      "type":   "highlight",        // flash a yellow box over a region
      "target": "question",         // "question" | "option:A" .. "option:D"
      "anchor": "the question reads as find",
      "hold":   0.5                 // optional: extra seconds to keep highlight on
    },
    {
      "type":   "write",            // hand-write a step into the write_area
      "anchor": "distance between 2 points",
      "text":   "d = sqrt((x_2-x_1)^2 + (y_2-y_1)^2)"
    },
    {
      "type":   "circle",           // draw a red ring around the correct option
      "target": "option:C",
      "anchor": "option c will be the answer",
      "hold":   3.0
    }
  ]
}
```

### Math markup in `text`

| Syntax | Renders as |
|--------|-----------|
| `sqrt(...)` | √ with radical sign + growing overline |
| `x^2` or `x^{n+1}` | superscript (raised, 62% size) |
| `x_1` or `x_{12}` | subscript (lowered, 62% size) |
| `+`, `-`, `=`, `(`, `)` | drawn at normal baseline |

All markup can be nested: `sqrt((x_2-x_1)^2 + (y_2-y_1)^2)` renders exactly as expected.

### Tips

- **Anchors don't need to be exact.** Fuzzy matching tolerates filler words and minor
  transcription errors. Use 4–8 distinctive words from a phrase the teacher says near
  that moment.
- **Anchors must stay in order.** The aligner moves strictly forward through the transcript.
- **`write_area` is in original slide pixels**, not output video pixels. Use a tool like
  Paint or Preview to find the coordinates before adding a `regions` override.
- **Caches speed up iteration.** After the first run, changing `solution.json` events/anchors
  only re-runs stages 2–6 (no Whisper, no OCR). Delete `.transcript.json` / `.ocr.json` to
  force a full rebuild.

Then build it:

```bash
python run.py build examples/<name> --out output/<name>.mp4
```

---

## Configuration reference

All settings live in [`src/explainer/config.py`](src/explainer/config.py) as frozen dataclasses
with documented defaults. Override via CLI flags, or construct `AppConfig` directly in code.

### `VideoConfig`

| Field | Default | Description |
|-------|---------|-------------|
| `width` | `1920` | Output canvas width |
| `height` | `1080` | Output canvas height |
| `fps` | `30` | Frames per second |
| `crf` | `18` | x264 quality (lower = better; 18 ≈ visually lossless) |

### `StyleConfig`

| Field | Default | Description |
|-------|---------|-------------|
| `pen_color` | `(12, 110, 60)` | Deep green RGB ink colour |
| `font_size` | `56` | Handwriting size in px at 1080p |
| `line_spacing` | `1.55` | Line gap as a multiple of `font_size` |
| `chars_per_second` | `14.0` | Writing speed (controls animation duration) |
| `jitter_px` | `2` | Max baseline wobble per character |
| `pen_tip_radius` | `5` | Moving ink dot radius in px |
| `highlight_color` | `(255, 214, 0)` | Yellow highlight fill |
| `highlight_alpha` | `90` | Highlight opacity (0–255) |
| `circle_color` | `(220, 30, 30)` | Red answer circle colour |
| `circle_width` | `6` | Circle stroke width in px |

### `TranscriptConfig`

| Field | Default | Description |
|-------|---------|-------------|
| `whisper_model` | `"base"` | `tiny` / `base` / `small` / `medium` / `large` |
| `cache` | `True` | Cache transcript next to the audio |

### `DereverbConfig`

| Field | Default | Description |
|-------|---------|-------------|
| `enabled` | `True` | Run local WPE (ignored if pack has a `narration`) |
| `sample_rate` | `32000` | Process at 32 kHz (voice band, keeps memory low) |
| `taps` | `50` | WPE filter length — key strength knob |
| `delay` | `3` | Frames that protect the direct signal from whitening |
| `iterations` | `5` | WPE EM iterations (more = slower but stronger) |
| `block_seconds` | `6.0` | Audio processed per block (bounds peak RAM) |
| `overlap_seconds` | `1.5` | Crossfade overlap between adjacent blocks |

---

## Audio cleanup

Room reverb ("echo") in a classroom recording can't be fully removed by a noise gate because
speech is nearly continuous — there are no clean gaps to gate, and reverb during speech can't
be gated away.

### Recommended: external echo remover + `narration` key

1. Run your audio through a dedicated service (e.g. [voice.ai echo remover](https://voice.ai/tools/echo-remover)).
2. Save the output as, e.g., `audio_clean.mp3` inside your question pack folder.
3. Add `"narration": "audio_clean.mp3"` to `solution.json`.

The pipeline uses the cleaned file directly — no WPE, no quality loss, instant mux.

### Built-in fallback: WPE dereverberation

If no `narration` is specified and `dereverb.enabled = True`, the pipeline applies
**Weighted Prediction Error** (WPE) dereverberation via `nara_wpe`:

- The signal is processed in **overlapping 6-second blocks** (configurable) with a linear crossfade
  stitch, so peak memory stays ~150 MB regardless of clip length.
- Achieved ~10–12% improvement in inter-syllable dip depth in testing — an audible reduction
  in reverb smearing during continuous speech.
- Increase `--dereverb-taps` for stronger removal at the cost of processing time.

---

## Tests

15 unit tests covering the non-trivial logic — no GPU, no network, no heavy models needed:

```bash
pytest -v
```

| Test file | What it covers |
|-----------|---------------|
| `test_align.py` | Exact match, fuzzy match, monotonic ordering, empty edge cases |
| `test_handwriting.py` | `sqrt` parsing, nested radicals, super/subscripts, atom positions |
| `test_layout.py` | OCR bounding-box grouping, region overrides, write-area detection |
| `test_question_and_timeline.py` | Pack loading, event validation, timeline timing, duration |

---

## Dependencies

| Package | Purpose |
|---------|---------|
| `openai-whisper` | Speech-to-text with word timestamps (pulls in `torch`) |
| `Pillow` | Drawing text, highlights, handwriting onto frames |
| `opencv-python` | Writing frames into a video file |
| `numpy` | Frame data ↔ array conversion |
| `easyocr` | OCR to detect question/option bounding boxes on the slide |
| `requests` | One-time download of the handwriting font |
| `nara_wpe` | WPE dereverberation (built-in echo-removal fallback) |
| `ffmpeg` (system) | Audio decoding/encoding and final video mux |

Install all Python dependencies:

```bash
pip install -r requirements.txt
```

Install ffmpeg separately:
- **Windows:** download from [ffmpeg.org](https://ffmpeg.org/download.html), then set `EXPLAINER_FFMPEG=C:\path\to\ffmpeg.exe`.
- **macOS:** `brew install ffmpeg`
- **Linux:** `sudo apt install ffmpeg`

---

## Design decisions

**Data-driven, not hard-coded.**
Every timing, coordinate, and formula lives in `solution.json`. The code is question-agnostic.
Add a new question pack in minutes; no Python required.

**Anchor-based timing, not manual timestamps.**
Teachers don't know frame numbers. Anchors are short phrases they naturally say, and Whisper
finds the exact moment automatically. Fuzzy + monotonic matching means loose anchors and
transcription errors still resolve correctly.

**One module per stage.**
Each stage (`transcribe`, `align`, `timeline`, `layout`, `handwriting`, `render`, `audio`, `mux`)
is independently importable and testable. The orchestrator (`pipeline.py`) just wires them together.

**Geometric math rendering, not glyph lookup.**
The handwriting font doesn't need a `√` or `²` glyph. Radical signs, superscripts, and subscripts
are drawn geometrically so they scale correctly and look consistent with the hand-written text.

**Memory-safe audio processing.**
WPE's working set is `O(freq × taps × frames)`, so processing a 70-second clip at full bandwidth
with high `taps` would require several GB. The implementation uses overlapping blocks with a
crossfade stitch, keeping peak memory around 150 MB regardless of clip length or tap count.

**Aggressive caching.**
Whisper and easyocr are slow on first run. Both are cached with content hashes so that iterating
on `solution.json` (the main authoring loop) costs nothing for stages 1 and 3.
