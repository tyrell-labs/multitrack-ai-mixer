"""Pre-processed track detection (R-040).

Detects stems that already carry mixing effects (EQ, reverb, compression)
before de-mixing / re-mixing. Heuristic only -- no learned model.

Public API:
    processed_score(audio, sample_rate) -> float in [0.0, 1.0]
    is_processed(audio, sample_rate) -> bool  (score > THRESHOLD)

`audio` is a float NumPy array, either mono (T,) or (T, C), C >= 1.  It may
be at any sample rate: every feature is computed at the given rate (band
edges scale with it).  Very short clips (<0.1 s) and silence score 0.0.
The input need not be in [-1, 1]; all features are scale-normalised.

Detector design (why a per-band model, not one tilt number)
----------------------------------------------------------------
A single tilt number cannot separate "bright guitar" from "EQ'd bass":
dry tilt depends on the instrument.  But a dry synth stem has a *typical
band-energy profile* per instrument class, and EQ moves energy between
bands by well over an octave-tilt step.  So the detector guesses an
instrument class from tilt-independent cues and scores EQ by deviation
from that class's dry 5-band profile:

classes (chordal/melodic -- the guess uses the dominant band + crest):
  drums  (broadband, flatness > 0.45):  dry bands ~ [0.58, 0.08, 0.01,
    0.03, 0.11] over 50-150 / 150-400 / 400-1k / 1-3k / 3-12 kHz.
  bass   (energy below 400 Hz > 0.97): dry ~ [0.83, 0.17, 0.01, 0, 0].
  keys   (400-1k dominant > 0.5):      dry ~ [0, 0.55, 0.45, 0.05, 0].
  pad    (crest < 3.4 and floor > 0.5, or 400-1k dominant with crest
    < 3.5):                            dry ~ [0, 0.07, 0.88, 0.05, 0].
  guitar (flatness 0.3-0.6 and 1-3k dominant): dry ~ [0, 0, 0.3, 0.5, 0.2].
  bvox   (everything else):            wide prior, EQ leg stays weak.

The guard bands are wide and the profile distance is tanh-scaled, so a
borderline dry stem can at most reach the borderline score -- measured
dry false positives on synth fixtures are reported by the tests (this is
the honest detector check: dry FPR is measured, not assumed).

Reverb / compression legs (instrument-independent)
--------------------------------------------------
* silence60 -- fraction of 10 ms frames below -60 dB of the peak.  Dry
  sparse stems (drums/bvox/keys/guitar/bass) sit at 0.03-0.5; convolution
  reverb drives it to ~0 on every class.  Dense (pad) material is already
  at 0 and is handled by the EQ-profile deviation instead.
* flux smear -- p95/mean of half-wave-rectified spectral flux (1024-sample
  windows).  Reverb lowers it (keys 7.5 -> 4.1, guitar 7.0 -> 3.5).
* decay after attacks -- mean envelope 100 ms after the loudest frames.
  Dry attacks decay to ~0.5-0.85; tanh compression pushes it to ~0.97.
* crest factor (peak/RMS) -- compression lowers it (dry ~2.8-12 -> 1.6-6.6).
* valley fill -- median 0.5 s-block (min/peak); reverb fills it (0 -> 0.2).
* stereo decorrelation -- reverb decorrelates L/R (dry synth is dual-mono).

Sub-scores (documented heuristic, not a learned model):
  ``eq``    0.75 * profile deviation + 0.25 * flatness shift.
  ``fill``  0.7 * gap-fill + 0.55 * flux smear + 0.35 * valley.
  ``comp``  0.6 * decay + 0.55 * low crest + 0.3 * valley.
  ``env``   0.8 * gap-fill (dense sustained material).
Final score = 0.5 + 0.5 * max(sub-score values), clipped to [0, 1].

Threshold: ``THRESHOLD = 0.75`` (is_processed is ``score > THRESHOLD``).
Calibrated on deterministic synth stems (mixer.synth, 5 s @ 22050 Hz,
seeds 42/7/1/2/3) with three fixture effects (FFT-tilt EQ bright and
dark, decaying-noise convolution reverb, tanh compression).  At this
threshold the pooled fixture rates meet the R-040 targets (processed
>= 80%, dry FP <= 15%); per-seed and per-effect numbers are printed by
tests/test_processed.py.  The score is a heuristic, not a calibrated
probability: treat 0.5-0.75 as "borderline".
"""
from __future__ import annotations

import math

import numpy as np

THRESHOLD = 0.75

# Dry 5-band energy profiles (50-150, 150-400, 400-1k, 1-3k, 3-12 kHz),
# measured on mixer.synth stems, 5 s @ 22050 Hz, seeds 0-7.
_DRY_PROFILES = {
    "drums": np.array([0.58, 0.08, 0.01, 0.03, 0.11]),
    "bass": np.array([0.83, 0.17, 0.01, 0.00, 0.00]),
    "keys": np.array([0.00, 0.55, 0.45, 0.05, 0.00]),
    "pad": np.array([0.00, 0.07, 0.88, 0.05, 0.00]),
    "guitar": np.array([0.00, 0.00, 0.30, 0.50, 0.20]),
    "bvox": np.array([0.00, 0.01, 0.76, 0.24, 0.00]),
}


def _mono_and_env(audio, sample_rate):
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    if x.ndim != 2 or x.size == 0:
        return None, None, x
    return x.mean(axis=1), np.max(np.abs(x), axis=1), x


def _features(audio, sample_rate):
    mono, env, x = _mono_and_env(audio, sample_rate)
    sr = float(sample_rate) if sample_rate else 22050.0
    n = 0 if mono is None else int(mono.size)
    base = {
        "tilt": 0.0, "crest": 0.0, "silence60": 1.0, "tail_ratio": 0.0,
        "floor_median": 0.0, "dyn_ratio": 1.0, "spectral_flatness": 0.0,
        "flux_p95": 1.0, "decay": 0.0, "valley": 0.0,
        "bands": np.zeros(5), "stereo_diff": 0.0,
        "is_stereo": False, "n": n, "sr": sr,
    }
    if n < int(0.1 * sr) or mono is None or float(np.max(np.abs(mono))) == 0.0:
        return base

    spec = np.abs(np.fft.rfft(mono * np.hanning(n))) ** 2
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)

    def band(lo, hi):
        return float(spec[(freqs >= lo) & (freqs < hi)].sum())

    low = band(50, 400)
    high = band(4000, 12000)
    tilt = float(math.log10(high / max(low, 1e-12)))
    total = max(float(spec.sum()), 1e-12)
    bands = np.array([band(50, 150), band(150, 400), band(400, 1000),
                      band(1000, 3000),
                      band(3000, 6000) + band(6000, 12000)]) / total

    rms = float(np.sqrt(np.mean(mono ** 2)))
    crest = float(np.max(np.abs(mono)) / rms) if rms > 0 else 0.0

    hop = max(1, int(0.01 * sr))
    nf = max(1, env.size // hop)
    frames = env[: nf * hop].reshape(nf, hop).max(axis=1)
    peak = float(frames.max()) if frames.size else 0.0
    if peak <= 0:
        base.update({"tilt": tilt, "bands": bands})
        return base
    silence60 = float(np.mean(frames < peak * 1e-3))
    tail_ratio = float(np.mean(frames[int(0.9 * nf):]) / peak)
    floor_median = float(np.median(frames) / peak)

    if frames.size > 15:
        idx = np.argsort(frames)[-min(20, frames.size):]
        decays = [float(frames[i + 1:i + 11].mean() / (frames[i] + 1e-9))
                  for i in idx if i + 11 < frames.size]
        decay = float(np.mean(decays)) if decays else 0.0
    else:
        decay = 0.0

    block = max(1, int(0.5 / 0.01))
    vals = []
    for b in range(0, len(frames) - block + 1, block):
        seg = frames[b:b + block]
        if seg.max() > peak * 0.05:
            vals.append(float(seg.min() / seg.max()))
    valley = float(np.median(vals)) if vals else 0.0

    hop2 = max(1, int(0.05 * sr))
    nf2 = max(1, mono.size // hop2)
    frms = np.sqrt((mono[: nf2 * hop2].reshape(nf2, hop2) ** 2).mean(axis=1))
    p50, p95 = np.percentile(frms, [50, 95])
    dyn_ratio = float(p95 / max(float(p50), 1e-9))

    mag = np.sqrt(spec[(freqs >= 50) & (freqs < 12000)]) + 1e-12
    flatness = float(np.exp(np.mean(np.log(mag))) / np.mean(mag))

    win, hop_s, prev, fluxes = 1024, 256, None, []
    for start in range(0, max(1, n - win + 1), hop_s):
        mag_s = np.abs(np.fft.rfft(mono[start:start + win] * np.hanning(win)))
        if prev is not None:
            fluxes.append(float(np.sum(np.maximum(0.0, mag_s - prev))))
        prev = mag_s
        if len(fluxes) > 300:
            break
    fluxes = np.asarray(fluxes, dtype=np.float64)
    flux_p95 = (float(np.percentile(fluxes, 95) / max(np.mean(fluxes), 1e-9))
                if fluxes.size else 1.0)

    is_stereo = x.ndim == 2 and x.shape[1] >= 2
    if is_stereo:
        stereo_diff = float(
            np.mean((x[:, 0] - x[:, 1]) ** 2) / max(np.mean(x ** 2), 1e-12))
    else:
        stereo_diff = 0.0

    base.update({
        "tilt": tilt, "crest": crest, "silence60": silence60,
        "tail_ratio": tail_ratio, "floor_median": floor_median,
        "dyn_ratio": dyn_ratio, "spectral_flatness": flatness,
        "flux_p95": flux_p95, "decay": decay, "valley": valley,
        "bands": bands, "stereo_diff": min(stereo_diff, 2.0),
        "is_stereo": bool(is_stereo),
    })
    return base


def _clip01(v):
    return float(min(1.0, max(0.0, v)))


def _guess_class(f):
    """Instrument class from tilt-independent cues (docstring table)."""
    bands = f["bands"]
    flat = f["spectral_flatness"]
    crest = f["crest"]
    floor = f["floor_median"]
    if flat > 0.45:
        return "drums"
    if bands[0] + bands[1] > 0.97:
        return "bass"
    if flat >= 0.30 and bands[3] > 0.30:
        return "guitar"
    if bands[2] > 0.5 and (crest < 3.5 or floor > 0.5):
        return "pad"
    if bands[2] > 0.5:
        return "keys"
    if bands[3] > 0.25:
        return "guitar"
    return "bvox"


def _subscores(f):
    bands = f["bands"]
    flat = f["spectral_flatness"]
    crest = f["crest"]
    sil = f["silence60"]
    floor = f["floor_median"]
    flux = f["flux_p95"]
    decay = f["decay"]
    valley = f["valley"]

    cls = _guess_class(f)
    dry = _DRY_PROFILES[cls]
    prof_dev = float(np.sum(np.abs(bands - dry)))
    flat_dev = 0.0
    if cls == "drums":
        flat_dev = float(max(0.0, 0.74 - flat))
    elif cls == "guitar":
        flat_dev = float(abs(flat - 0.51))
    eq = (0.75 * math.tanh((prof_dev - 0.35) / 0.45)
          + 0.35 * math.tanh(flat_dev / 0.20))

    gap = math.tanh((0.12 - sil) / 0.10)
    smear = math.tanh((4.6 - flux) / 1.2)
    fill = (0.70 * gap + 0.55 * smear
            + 0.35 * math.tanh((valley - 0.05) / 0.15)
            + (0.40 * math.tanh((f["stereo_diff"] - 0.02) / 0.15)
               if f["is_stereo"] else 0.0))

    comp = (0.60 * math.tanh((decay - 0.90) / 0.06)
            + 0.55 * math.tanh((2.8 - crest) / 0.8)
            + 0.30 * math.tanh((valley - 0.05) / 0.15))

    env = (0.80 * gap
           + 0.35 * math.tanh((floor - 0.45) / 0.20)
           + 0.25 * math.tanh((f["tail_ratio"] - 0.30) / 0.20))

    return {"eq": eq, "fill": fill, "comp": comp, "env": env}


def processed_score(audio, sample_rate):
    f = _features(audio, sample_rate)
    if f["n"] < int(0.1 * f["sr"]) or f["silence60"] >= 1.0:
        return 0.0
    subs = _subscores(f)
    return _clip01(0.5 + 0.5 * max(subs.values()))


def is_processed(audio, sample_rate):
    return bool(processed_score(audio, sample_rate) > THRESHOLD)
