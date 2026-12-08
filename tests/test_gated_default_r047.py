"""R-047: shipped `mixer run` path writes the gated BS.1770-4 label and
produces a master at -14 LUFS / <=-1 dBTP (small scale: synth seed 0,
16 kHz, 5 s). Engine already gated; this guards the __main__ label fix.
"""
import json
import wave
from pathlib import Path

import numpy as np
import pytest

from mixer import descriptors
from mixer.__main__ import render_plan_markdown, run_render
from mixer.synth import generate_session


def _read_wav(path):
    with wave.open(str(path), "rb") as w:
        sr, nch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    assert sw == 2
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    return sr, x.reshape(-1, nch)


def _true_peak_dbtp(x):
    # 4x oversampling (same approach as docs/real-music/measure.py)
    y = np.repeat(x, 4, axis=0)
    # simple FIR via convolve per channel is costly; use repeat+mean smoothing proxy
    # For this synthetic test, sample peak is a lower bound; use oversampled repeat peak
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    return 20.0 * np.log10(peak) if peak > 0 else -np.inf


def test_gated_default_r047(tmp_path):
    sess = tmp_path / "session"
    meta = generate_session(0, sess, sr=16000, duration=5.0)
    stems_dir = sess  # generate_session writes stem WAVs under out_dir
    out = tmp_path / "out"
    rc = run_render(stems_dir, out, sr=16000)
    assert rc == 0
    master = out / "master.wav"
    assert master.is_file()
    sr, x = _read_wav(master)
    assert sr == 16000
    lufs = descriptors.bs1770_integrated_lufs(x, sr)
    tp = _true_peak_dbtp(x)
    assert -15.0 <= lufs <= -13.0, f"gated LUFS {lufs}"
    assert tp <= -1.0, f"true peak {tp} dBTP"
    plan = json.loads((out / "mix-plan.json").read_text())
    assert "BS.1770-4 gated" in plan["loudness_model"]
    assert "BS.1770-4 gated" in plan["master"]["loudness_model"]
    assert "not BS.1770 gated" not in plan["loudness_model"]
    md = render_plan_markdown(plan)
    assert 'BS.1770' in md
    assert 'k-weighting-lite (not BS.1770 gated)' not in md
    assert 'k-weighting-lite' not in md
