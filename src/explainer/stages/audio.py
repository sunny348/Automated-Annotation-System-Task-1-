"""Stage 5 — Optional WPE dereverberation of the narration.

Classroom recordings often carry room reverb (a trailing "echo"). This stage
runs **WPE** (Weighted Prediction Error) dereverberation — a standard linear-
prediction method that suppresses the late reverberation tail while leaving
the direct speech intact.  WPE works on a single channel and on continuous
speech, where a simple noise gate cannot help.

Block-wise processing
---------------------
WPE's working set is ``O(freq × taps × frames)`` complex values, which can
blow memory on long clips.  Audio is therefore split into overlapping
``block_seconds``-long chunks, each processed independently, then stitched
with a linear crossfade.  Peak memory stays roughly constant (~150 MB for
default settings) regardless of clip length.

Audio I/O is delegated to :func:`~explainer.utils.ffmpeg.decode_mono` and
:func:`~explainer.utils.ffmpeg.encode_wav`; no extra audio library is needed.
"""
from __future__ import annotations

import gc
from pathlib import Path

import numpy as np

from ..config import DereverbConfig
from ..utils.ffmpeg import decode_mono, encode_wav


def _wpe_block(y_block: np.ndarray, cfg: DereverbConfig) -> np.ndarray:
    """Run WPE on one mono time-domain block; return a same-length array.

    WPE's working set is O(freq × taps × frames) complex values, so it is
    invoked per block to keep peak memory bounded regardless of clip length.
    """
    from nara_wpe.utils import istft, stft
    from nara_wpe.wpe import wpe

    opts = dict(size=cfg.stft_size, shift=cfg.stft_shift)
    Y = stft(y_block[None, :], **opts).transpose(2, 0, 1)               # (F, D, T)
    Z = wpe(Y, taps=cfg.taps, delay=cfg.delay, iterations=cfg.iterations,
            statistics_mode="full")
    z = istft(Z.transpose(1, 2, 0), **opts)[0]                          # (samples,)
    del Y, Z
    gc.collect()

    out = np.nan_to_num(z)
    n = len(y_block)
    if len(out) < n:
        out = np.pad(out, (0, n - len(out)))
    return out[:n]


def dereverb(
    in_path: Path,
    out_path: Path,
    ffmpeg: str,
    cfg: DereverbConfig | None = None,
) -> Path:
    """Dereverberate *in_path* with block-wise WPE and write result to *out_path*.

    The signal is split into overlapping blocks, processed independently, then
    stitched with a linear crossfade so memory stays flat even on long clips.
    """
    cfg = cfg or DereverbConfig()
    sr = cfg.sample_rate
    y = decode_mono(in_path, ffmpeg, sr)
    n = len(y)

    block = max(int(cfg.block_seconds * sr), cfg.stft_size * 4)
    ov = min(int(cfg.overlap_seconds * sr), block // 2)
    out = np.zeros(n, dtype=np.float32)

    if n <= block:
        out = _wpe_block(y, cfg).astype(np.float32)
    else:
        step = block - ov
        fade = np.linspace(0.0, 1.0, ov, dtype=np.float32) if ov else None
        start = 0
        while start < n:
            end = min(start + block, n)
            z = _wpe_block(y[start:end], cfg).astype(np.float32)
            if start == 0 or fade is None:
                out[start:end] = z
            else:
                out[start:start + ov] = out[start:start + ov] * (1 - fade) + z[:ov] * fade
                out[start + ov:end] = z[ov:]
            if end >= n:
                break
            start += step

    peak = float(np.max(np.abs(out))) or 1.0
    out = (out / peak) * 0.97   # normalise, leave a little headroom
    return encode_wav(out, out_path, ffmpeg, sr)
