"""Flask web frontend for the Explainer Video Generator.

Lets you upload a slide image, a narration audio file, and edit the
``solution.json`` (events + anchor phrases) in the browser, then runs the
6-stage pipeline in a background thread and streams progress back. When the
build finishes the resulting MP4 is played inline and offered for download.

Run it with::

    python run_web.py              # from the project root
    # or
    python web/app.py

then open http://127.0.0.1:5000 in a browser.

Why a JSON editor and not just audio + image?  The pipeline cannot invent the
storyboard: ``solution.json`` is what tells it *what* to highlight / write /
circle and *which spoken phrase* times each event.  The editor is pre-filled
with the bundled "distance" example as a starting template.
"""
from __future__ import annotations

import io
import json
import sys
import threading
import traceback
import uuid
from dataclasses import replace
from pathlib import Path

# Make the in-tree package importable without an editable install.
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from flask import Flask, abort, jsonify, render_template, request, send_file  # noqa: E402

from explainer import AppConfig, TranscriptConfig, VideoConfig, build_video  # noqa: E402

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024  # 200 MB upload cap

# Where each job's pack folder + output.mp4 live.
WORK = ROOT / "output" / "web_jobs"
WORK.mkdir(parents=True, exist_ok=True)

ALLOWED_IMG = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
ALLOWED_AUD = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}

# job_id -> {"status", "log": [str], "error": str|None, "out": Path|None, "title"}
JOBS: dict[str, dict] = {}
# Heavy ML (whisper + render) — run one build at a time to bound memory and to
# keep the stdout redirect below race-free.
_BUILD_LOCK = threading.Lock()


class _LogWriter(io.TextIOBase):
    """File-like sink that appends pipeline stdout into a job's log list."""

    def __init__(self, sink: list[str]) -> None:
        self._sink = sink
        self._buf = ""

    def write(self, s: str) -> int:  # type: ignore[override]
        # build_video uses end="\r" for the per-frame counter; treat \r like \n
        # so the browser sees incremental progress lines.
        self._buf += s
        while "\n" in self._buf or "\r" in self._buf:
            nl = self._buf.find("\n")
            cr = self._buf.find("\r")
            idx = min(p for p in (nl, cr) if p != -1)
            line = self._buf[:idx].strip()
            self._buf = self._buf[idx + 1:]
            if line:
                self._sink.append(line)
        return len(s)

    def flush(self) -> None:  # noqa: D401
        if self._buf.strip():
            self._sink.append(self._buf.strip())
            self._buf = ""


def _safe_ext(filename: str, allowed: set[str], default: str) -> str:
    ext = Path(filename or "").suffix.lower()
    return ext if ext in allowed else default


def _build_config(form) -> AppConfig:
    cfg = AppConfig()
    model = (form.get("model") or "").strip()
    if model:
        cfg = replace(cfg, transcript=replace(cfg.transcript, whisper_model=model))
    vid = {}
    for key in ("width", "height", "fps"):
        val = (form.get(key) or "").strip()
        if val:
            vid[key] = int(val)
    if vid:
        cfg = replace(cfg, video=replace(cfg.video, **vid))
    if form.get("no_dereverb") in ("1", "true", "on", "yes"):
        cfg = replace(cfg, dereverb=replace(cfg.dereverb, enabled=False))
    return cfg


def _run_job(job_id: str, pack_dir: Path, out_path: Path, cfg: AppConfig) -> None:
    job = JOBS[job_id]
    job["log"].append("queued — waiting for an available build slot …")
    with _BUILD_LOCK:
        job["status"] = "running"
        job["log"].append("build started")
        writer = _LogWriter(job["log"])
        from contextlib import redirect_stdout

        try:
            with redirect_stdout(writer):
                build_video(pack_dir, out_path, cfg=cfg)
            writer.flush()
            if not out_path.exists():
                raise RuntimeError("pipeline finished but no output file was produced")
            job["out"] = out_path
            job["status"] = "done"
            job["log"].append("✓ video ready")
        except Exception as exc:  # noqa: BLE001 — surface any pipeline failure to the UI
            writer.flush()
            job["status"] = "error"
            job["error"] = f"{type(exc).__name__}: {exc}"
            job["log"].append("✗ " + job["error"])
            job["log"].append(traceback.format_exc())


@app.route("/")
def index():
    template = (ROOT / "examples" / "distance" / "solution.json")
    try:
        sample = template.read_text(encoding="utf-8")
    except OSError:
        sample = "{\n  \"events\": []\n}\n"
    return render_template("index.html", sample_solution=sample)


@app.route("/build", methods=["POST"])
def build():
    image = request.files.get("image")
    audio = request.files.get("audio")
    solution_text = request.form.get("solution", "")

    if not image or not image.filename:
        return jsonify(error="No image uploaded."), 400
    if not audio or not audio.filename:
        return jsonify(error="No audio uploaded."), 400

    # Validate the solution JSON up front so the user gets an immediate error.
    try:
        data = json.loads(solution_text)
    except json.JSONDecodeError as exc:
        return jsonify(error=f"solution.json is not valid JSON: {exc}"), 400
    if not isinstance(data, dict) or not data.get("events"):
        return jsonify(error="solution.json must be an object with a non-empty 'events' list."), 400

    img_ext = _safe_ext(image.filename, ALLOWED_IMG, ".png")
    aud_ext = _safe_ext(audio.filename, ALLOWED_AUD, ".mp3")

    job_id = uuid.uuid4().hex[:12]
    pack_dir = WORK / job_id
    pack_dir.mkdir(parents=True, exist_ok=True)

    slide_name = f"slide{img_ext}"
    audio_name = f"audio{aud_ext}"
    image.save(pack_dir / slide_name)
    audio.save(pack_dir / audio_name)

    # Force the pack to point at exactly the files we just saved, regardless of
    # what the user typed for "slide"/"audio".
    data["slide"] = slide_name
    data["audio"] = audio_name
    (pack_dir / "solution.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    cfg = _build_config(request.form)
    out_path = pack_dir / "output.mp4"

    JOBS[job_id] = {
        "status": "queued",
        "log": [],
        "error": None,
        "out": None,
        "title": data.get("title", job_id),
    }
    threading.Thread(
        target=_run_job, args=(job_id, pack_dir, out_path, cfg), daemon=True
    ).start()

    return jsonify(job_id=job_id)


@app.route("/status/<job_id>")
def status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return jsonify(error="unknown job"), 404
    return jsonify(
        status=job["status"],
        log=job["log"],
        error=job["error"],
        title=job["title"],
        ready=job["status"] == "done",
    )


@app.route("/video/<job_id>")
def video(job_id: str):
    job = JOBS.get(job_id)
    if not job or job["status"] != "done" or not job["out"]:
        abort(404)
    download = request.args.get("download") == "1"
    name = f"{job['title'].replace(' ', '_') or job_id}.mp4"
    return send_file(
        job["out"], mimetype="video/mp4", as_attachment=download, download_name=name
    )


if __name__ == "__main__":
    # threaded=True so status polling stays responsive while a build runs.
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
