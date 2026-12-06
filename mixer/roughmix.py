"""Rough mix as intent (R-039).

Estimate per-stem level/pan from a user-made stereo rough mix and blend a
baseline mix toward that rough mix.

Pan convention matches ``mixer/edits.py`` (``_apply_pan``): constant-power
(equal-power) law, pan in [-1, 1], angle = (pan + 1) * pi / 4, left gain
cos(angle), right gain sin(angle).  This module inverts that law exactly.

Only stdlib + numpy.  Offline.
"""
from __future__ import annotations

import math
from typing import Dict, List, Union

import numpy as np

# Gain floor guard for g <= 0: log10(0) is undefined, so a silent stem is
# reported at a finite very quiet level instead of -inf.
_GAIN_FLOOR = 1e-12


def _to_stereo(audio: np.ndarray) -> np.ndarray:
    """Return audio as float64 (T, 2). Mono (T,) or (T, 1) is treated as L=R."""
    a = np.asarray(audio, dtype=np.float64)
    if a.ndim == 1:
        a = np.stack([a, a], axis=1)
    elif a.ndim == 2:
        if a.shape[1] == 1:
            a = np.concatenate([a, a], axis=1)
        elif a.shape[1] != 2:
            raise ValueError(f"expected mono or stereo audio, got shape {a.shape}")
    else:
        raise ValueError(f"expected 1D or 2D audio, got shape {a.shape}")
    return a


def estimate_levels_pans(
    stems: Union[Dict[str, np.ndarray], List[np.ndarray]],
    rough: np.ndarray,
    sample_rate: int,
) -> List[dict]:
    """Estimate per-stem gain (dB) and pan from a rough mix, by least squares.

    ``stems`` is a dict track_id -> stereo (T, 2) array, or a list of arrays
    (ids ``stem_0..``). ``rough`` is (T, 2). Mono stems/rough ((T,) or
    (T, 1)) are treated as L=R. ``sample_rate`` is accepted for API
    consistency; the regression itself is sample-rate independent.

    Design matrix: each stem contributes two columns, its L and R channels
    flattened together, so the least-squares solution gives per-stem
    per-channel gains gL, gR with rough ~= sum_i (gL_i * L_i + gR_i * R_i).
    Level: g = sqrt(gL^2 + gR^2), gain_db = 20*log10(g) (g <= 0 is guarded
    to _GAIN_FLOOR). Pan: theta = atan2(gR, gL), pan = theta / (pi/4) - 1,
    the exact inverse of the constant-power law in mixer/edits.py, i.e.
    gL = g*cos((pan+1)*pi/4), gR = g*sin((pan+1)*pi/4).

    Returns a list of dicts {track_id, gain_db, pan} in stem order.
    """
    if isinstance(stems, dict):
        track_ids = list(stems.keys())
        stem_list = [stems[k] for k in track_ids]
    else:
        stem_list = list(stems)
        track_ids = [f"stem_{i}" for i in range(len(stem_list))]

    if len(stem_list) == 0:
        return []

    rough_stereo = _to_stereo(rough)
    n = rough_stereo.shape[0]
    cols: List[np.ndarray] = []
    for s in stem_list:
        st = _to_stereo(s)
        if st.shape[0] != n:
            raise ValueError(
                f"stem length {st.shape[0]} does not match rough length {n}"
            )
        cols.append(st[:, 0].ravel())
        cols.append(st[:, 1].ravel())
    design = np.column_stack(cols)  # (2T, 2 * n_stems)
    target = rough_stereo.ravel()  # (2T,) flattened together, matching design

    sol, *_ = np.linalg.lstsq(design, target, rcond=None)

    results: List[dict] = []
    for i, tid in enumerate(track_ids):
        g_l = float(sol[2 * i])
        g_r = float(sol[2 * i + 1])
        g = math.hypot(g_l, g_r)
        gain_db = float(20.0 * math.log10(g if g > 0.0 else _GAIN_FLOOR))
        theta = math.atan2(g_r, g_l)
        pan = float(theta / (math.pi / 4.0) - 1.0)
        pan = max(-1.0, min(1.0, pan))
        results.append({"track_id": tid, "gain_db": gain_db, "pan": pan})
    return results


def blend_toward_rough(baseline: np.ndarray, rough: np.ndarray, weight: float) -> np.ndarray:
    """Linear blend: baseline*(1-w) + rough*w, with weight clipped to [0, 1]."""
    w = float(np.clip(float(weight), 0.0, 1.0))
    b = np.asarray(baseline, dtype=np.float64)
    r = np.asarray(rough, dtype=np.float64)
    return b * (1.0 - w) + r * w
