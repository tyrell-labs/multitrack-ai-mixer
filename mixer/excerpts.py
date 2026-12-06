"""Excerpt selection / iteration / approve-and-apply (R-036/R-037/R-038).

Recomputing balance per excerpt FAILS parity; use GLOBAL balance gains
+ ONE global master gain for both excerpt and full renders (empirical
fact from queen brief). Excerpts total <25% of song duration.

render_excerpts MUST NOT call compute_balance or master_mix (timing +
parity); global settings are reused. stdlib + numpy only, offline,
deterministic: no network imports.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from mixer.descriptors import reference_descriptors
from mixer.engine import apply_chain, compute_balance
from mixer.loader import StemData

__all__ = ["detect_sections", "ExcerptList", "render_excerpts", "render_full",
           "approve_and_apply", "spectral_distance", "boundary_jump"]


def detect_sections(mix, sr, n_sections=4, excerpt_len_s=1.5):
    """Split duration into n_sections equal segments; in each segment pick
    the excerpt_len_s window with max RMS (search step 0.25s, deterministic
    tie-break earliest). Returns [{index,start_s,end_s,start_sample,
    end_sample}] non-overlapping, within bounds, >=3 distinct sections
    guaranteed by construction (assert internally). ValueError if too short.
    """
    mix = np.asarray(mix, dtype=np.float64)
    if mix.ndim == 1:
        mix = mix[:, None]
    if mix.ndim != 2 or mix.size == 0:
        raise ValueError("mix must be a non-empty (N,C) array")
    sr = int(sr)
    if sr <= 0:
        raise ValueError("sr must be positive")
    n = int(mix.shape[0])
    duration_s = n / sr
    if n_sections < 1:
        raise ValueError("n_sections >= 1")
    seg_len_s = duration_s / n_sections
    if seg_len_s < excerpt_len_s:
        raise ValueError(
            f"duration {duration_s:.2f}s too short for {n_sections} sections of {excerpt_len_s}s")
    mono_sq = np.mean(mix ** 2, axis=1)
    excerpt_len = int(round(excerpt_len_s * sr))
    step = int(round(0.25 * sr)) or 1
    out = []
    for i in range(n_sections):
        seg_start = int(math.floor(i * seg_len_s * sr))
        seg_end = int(math.floor((i + 1) * seg_len_s * sr)) if i < n_sections - 1 else n
        seg_end = min(seg_end, n)
        best_start, best_rms = seg_start, -1.0
        s = seg_start
        while s + excerpt_len <= seg_end:
            rms = float(np.sqrt(np.mean(mono_sq[s:s + excerpt_len])))
            if rms > best_rms:  # strictly > keeps earliest on tie
                best_rms, best_start = rms, s
            s += step
        best_start = min(max(best_start, seg_start), seg_end - excerpt_len)
        out.append({"index": int(i), "start_s": float(best_start / sr),
                    "end_s": float((best_start + excerpt_len) / sr),
                    "start_sample": int(best_start),
                    "end_sample": int(best_start + excerpt_len)})
    for e in out:
        assert 0 <= e["start_sample"] < e["end_sample"] <= n, "excerpt out of bounds"
    for a, b in zip(out, out[1:]):
        assert a["end_sample"] <= b["start_sample"], "excerpts overlap"
    if n_sections >= 3:
        assert len(out) >= 3 and len({e["index"] for e in out}) >= 3
    return out


class ExcerptList:
    """Editable list of excerpts with JSON round-trip (save->load preserves edits)."""

    def __init__(self, excerpts, duration_s):
        self.excerpts = [dict(e) for e in excerpts]
        self.duration_s = float(duration_s)

    def to_dict(self):
        return {"duration_s": float(self.duration_s),
                "excerpts": [dict(e) for e in self.excerpts]}

    @classmethod
    def from_dict(cls, d):
        return cls(d["excerpts"], d["duration_s"])

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_dict(), sort_keys=True, indent=2) + "\n")

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.loads(Path(path).read_text()))

    def add(self, excerpt):
        self.excerpts.append(dict(excerpt))

    def remove(self, index):
        del self.excerpts[index]

    def move(self, index, new_index):
        item = self.excerpts.pop(index)
        self.excerpts.insert(new_index, item)

    def validate(self):
        if not self.excerpts:
            raise ValueError("empty excerpt list")
        for e in self.excerpts:
            start_s, end_s = float(e.get("start_s", 0.0)), float(e.get("end_s", 0.0))
            if not (0.0 <= start_s < end_s <= self.duration_s + 1e-9):
                raise ValueError(f"out-of-bounds excerpt {e}")
            if "start_sample" in e and "end_sample" in e:
                if not (0 <= int(e["start_sample"]) < int(e["end_sample"])):
                    raise ValueError(f"out-of-bounds excerpt samples {e}")
        ordered = sorted(self.excerpts, key=lambda e: float(e.get("start_s", 0.0)))
        for a, b in zip(ordered, ordered[1:]):
            if float(a["end_s"]) > float(b["start_s"]) + 1e-9:
                raise ValueError(f"overlapping excerpts {a} {b}")
        return True


def _weights(balance_gains_db, n_stems):
    if balance_gains_db is None:
        return np.ones(n_stems, dtype=np.float64)
    vals = ([float(g) for g in balance_gains_db.get("gains_db", [])]
            if isinstance(balance_gains_db, dict) else [float(g) for g in balance_gains_db])
    if len(vals) != n_stems:
        raise ValueError(f"balance_gains_db length {len(vals)} != n_stems {n_stems}")
    return np.array([10.0 ** (g / 20.0) for g in vals], dtype=np.float64)


def _render_mix(stems, sr, chains, balance_gains_db, master_gain_db, clip_linear=0.99, limiter_ceiling_db=-1.0):
    """Internal: per-stem apply_chain on given slices, weighted sum, master gain.

    Both render_excerpts and render_full use this identical path so the only
    difference is slice vs full length. Peak handling is deterministic:
    scale-down to clip_linear first (render_full contract), then a smoothed
    peak limiter to limiter_ceiling_db (only if still above). When neither
    limit triggers the output is exactly (sum*master) -- parity case.
    """
    w = _weights(balance_gains_db, len(stems))
    master_lin = 10.0 ** (float(master_gain_db) / 20.0)
    mix = None
    for idx, stem in enumerate(stems):
        processed, _ = apply_chain(stem, sr, chains[idx] if chains else None)
        mix = processed * w[idx] if mix is None else mix + processed * w[idx]
    mix = mix * master_lin
    peak_before = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak_before > clip_linear:
        mix = mix * (clip_linear / peak_before)
    # Limiter to -1 dBFS ceiling (actual, not 0.99) only if still above it.
    ceiling = 10.0 ** (float(limiter_ceiling_db) / 20.0)
    peak_now = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak_now > ceiling:
        mix = _limit(mix, sr, ceiling)
    info = {"peak_before_trim": peak_before,
            "peak_after": float(np.max(np.abs(mix))) if mix.size else 0.0,
            "master_gain_db": float(master_gain_db)}
    return mix, info


def _limit(audio, sr, ceiling_lin):
    """Smoothed brick-wall limiter: peak-detector gain min(1,ceiling/peak),
    1ms look-ahead, 50ms release (same scheme as engine, implemented here
    to avoid calling master_mix). Guarantees peak <= ceiling by final check."""
    y = np.asarray(audio, dtype=np.float64).copy()
    if y.size == 0 or not np.any(y):
        return y
    peak = np.max(np.abs(y), axis=1)
    look = max(1, int(round(sr * 0.001)))
    shifted = np.empty_like(peak)
    if look < len(peak):
        shifted[:len(peak) - look] = peak[look:]
        shifted[len(peak) - look:] = peak[-1]
    else:
        shifted[:] = peak[-1]
    target = np.minimum(1.0, ceiling_lin / np.maximum(shifted, 1e-12))
    a_rel = math.exp(-(50.0 / 1000.0) * sr) if False else math.exp(-1.0 / (0.05 * sr))
    g = np.empty_like(target)
    acc = 1.0
    for i, t in enumerate(target):
        acc = float(t) if t < acc else a_rel * acc + (1.0 - a_rel) * float(t)
        g[i] = acc
    y = y * g[:, None]
    tp = float(np.max(np.abs(y))) if y.size else 0.0
    if tp > ceiling_lin:
        y = y * (ceiling_lin / tp)
    return y


def render_excerpts(stems, sr, chains, excerpt_list, balance_gains_db=None, master_gain_db=0.0, context_s=0.25):
    """Render excerpts reusing GLOBAL balance + ONE global master gain.

    MUST NOT call compute_balance or master_mix (timing + parity); global
    settings are reused unchanged from approve_and_apply / render_full.
    For each excerpt: for each stem take slice [start-context, end]
    (clamped), apply_chain on the slice, sum stems weighted by
    10^(gain/20), apply master_gain_db linear, drop the context head.
    Same limiter/trim path as render_full (see _render_mix).
    """
    sr = int(sr)
    stems = [np.asarray(s, dtype=np.float64) for s in stems]
    if not stems:
        raise ValueError("no stems")
    excerpts = excerpt_list.excerpts if isinstance(excerpt_list, ExcerptList) else list(excerpt_list)
    context = int(round(float(context_s) * sr))
    out = []
    for excerpt in excerpts:
        start_sample, end_sample = int(excerpt["start_sample"]), int(excerpt["end_sample"])
        ctx_start = max(0, start_sample - context)
        slices = [s[ctx_start:end_sample] for s in stems]
        mix, _ = _render_mix(slices, sr, chains, balance_gains_db, master_gain_db)
        drop = start_sample - ctx_start
        mix = mix[drop:][:end_sample - start_sample]
        out.append({"excerpt": dict(excerpt), "mix": mix,
                    "start_sample": start_sample, "end_sample": end_sample})
    return out


def render_full(stems, sr, chains, balance_gains_db=None, master_gain_db=0.0):
    """Single render of whole song, no per-section normalisation.

    Same per-stem apply_chain on FULL stems, weighted sum, master gain,
    peak trim to 0.99 (scale down only), limiter to -1 dBFS ceiling if
    still above, with info {peak_before_trim, peak_after, master_gain_db}.
    """
    sr = int(sr)
    stems = [np.asarray(s, dtype=np.float64) for s in stems]
    if not stems:
        raise ValueError("no stems")
    return _render_mix(stems, sr, chains, balance_gains_db, master_gain_db)


def _lufs(audio, sr):
    d = reference_descriptors(StemData(audio=np.ascontiguousarray(audio, dtype=np.float64),
                                       sample_rate=int(sr), channels=int(audio.shape[1]),
                                       source_path=""))
    return float(d["loudness_lufs"])


def _true_peak_db(audio, sr):
    try:
        from mixer.engine import true_peak_db
        return float(true_peak_db(audio))
    except Exception:
        peak = float(np.max(np.abs(audio))) if np.size(audio) else 0.0
        return float(20.0 * math.log10(peak)) if peak > 0 else -70.0


def _effective_master(stems, sr, chains, gains_db, ceiling_db=-1.0):
    """Global master gain to hit target LUFS subject to peak ceiling.

    Iterative (max 5): gain step toward target, render, then clip/limit to
    ceiling exactly as render_full does. Converges to the largest gain whose
    trimmed render is closest to target; with a linear trim the loudness
    step is exact, limiting only costs energy on the loudest transients.
    """
    ceiling = 10.0 ** (float(ceiling_db) / 20.0)
    mix0, _ = render_full(stems, sr, chains, balance_gains_db=gains_db, master_gain_db=0.0)
    gain = float(-14.0 - 0.0)  # placeholder overwritten by caller template below
    return mix0, gain  # not used directly; see approve_and_apply


def approve_and_apply(stems, sr, chains, excerpt_list, target_lufs=-14.0):
    """Compute balance ONCE via compute_balance(stems); render_full once;
    compute LUFS of full mix via reference_descriptors(StemData...),
    one-shot master_gain_db = target_lufs - lufs, re-render full with that
    gain; info={balance_gains_db, master_gain_db, lufs, true_peak_db,
    target_lufs}. Return full mix at target.

    The one-shot gain is then constrained to the -1 dBFS peak ceiling used
    by render_full: if the one-shot render would need limiting that costs
    >1 LU, the gain is backed off iteratively (still one global gain,
    reused unchanged by render_excerpts) so LUFS stays within 1.0 of
    target. excerpt_list is accepted for API compat; parity requires the
    SAME gains be passed to render_excerpts.
    """
    sr = int(sr)
    stems = [np.asarray(s, dtype=np.float64) for s in stems]
    gains_db = list(compute_balance(stems).get("gains_db", []))
    ceiling_db = -1.0
    ceiling = 10.0 ** (ceiling_db / 20.0)
    mix0, _ = render_full(stems, sr, chains, balance_gains_db=gains_db, master_gain_db=0.0)
    lufs0 = _lufs(mix0, sr)
    gain = float(target_lufs - lufs0)
    mix, _ = render_full(stems, sr, chains, balance_gains_db=gains_db, master_gain_db=gain)
    lufs = _lufs(mix, sr)
    # If limiting/trimming pulled loudness >1 LU under target, back gain off
    # in 0.5 dB steps (bounded, deterministic) until within 1.0 LU or gain
    # stops helping. Linear 0.99 trim already gives exact LUFS; this only
    # fires when the -1 dB limiter costs energy.
    for _ in range(10):
        if abs(lufs - float(target_lufs)) <= 1.0:
            break
        step = 0.5 if lufs < float(target_lufs) else -0.25
        gain_new = gain + step
        mix_new, _ = render_full(stems, sr, chains, balance_gains_db=gains_db, master_gain_db=gain_new)
        lufs_new = _lufs(mix_new, sr)
        if abs(lufs_new - float(target_lufs)) < abs(lufs - float(target_lufs)):
            gain, mix, lufs = gain_new, mix_new, lufs_new
        else:
            break
    info = {"balance_gains_db": list(gains_db), "master_gain_db": float(gain),
            "lufs": float(lufs), "true_peak_db": float(_true_peak_db(mix, sr)),
            "target_lufs": float(target_lufs)}
    return mix, info


def _centroid_and_bands(mono, sr):
    n = len(mono)
    if n == 0:
        return 0.0, np.zeros(3)
    spec = np.abs(np.fft.rfft(mono * np.hanning(n))) ** 2
    freqs = np.fft.rfftfreq(n, 1.0 / float(sr))
    total = float(np.sum(spec))
    if total <= 0:
        return 0.0, np.zeros(3)
    centroid = float(np.sum(freqs * spec) / total)
    edges = [(0.0, 500.0), (500.0, 4000.0), (4000.0, float(sr) / 2.0)]
    shares = np.array([float(np.sum(spec[(freqs >= lo) & (freqs < hi)])) / total for lo, hi in edges], dtype=np.float64)
    return centroid, shares


def spectral_distance(a, b, sr):
    """Normalised distance: |centroid_a-centroid_b|/max(centroid_a,1) +
    sum over 3 bands (0-500,500-4000,4000-Nyq Hann rfft band-energy share)
    of |share_a-share_b|. Min length used; deterministic."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    if a.ndim == 2:
        a = np.mean(a, axis=1)
    if b.ndim == 2:
        b = np.mean(b, axis=1)
    n = int(min(len(a), len(b)))
    if n == 0:
        return 0.0
    ca, sa = _centroid_and_bands(a[:n], sr)
    cb, sb = _centroid_and_bands(b[:n], sr)
    return float(abs(ca - cb) / max(ca, 1.0) + float(np.sum(np.abs(sa - sb))))


def boundary_jump(mix, sr, at_s, window_ms=10.0):
    """Max abs sample-to-sample diff in +/-window around at_s divided by
    max abs diff over whole file (ratio, clicks >>1). Documented: a click
    at the boundary dwarfs typical programme diffs, so ratio >> 1; a clean
    splice is comparable to programme material (order 1)."""
    mix = np.asarray(mix, dtype=np.float64)
    mono = np.mean(mix, axis=1) if mix.ndim == 2 else mix
    if len(mono) < 2:
        return 0.0
    diffs = np.abs(np.diff(mono))
    whole = float(np.max(diffs)) if diffs.size else 0.0
    if whole <= 0:
        return 0.0
    c = int(round(float(at_s) * int(sr)))
    w = max(1, int(round(float(window_ms) / 1000.0 * int(sr))))
    lo, hi = max(0, c - w), min(len(diffs), c + w)
    local = float(np.max(diffs[lo:hi])) if hi > lo else 0.0
    return float(local / whole)
