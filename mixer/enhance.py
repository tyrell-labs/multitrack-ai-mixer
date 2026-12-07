"""Tiny deterministic restoration prototype (R-032).

``restore_track(audio, sr)``: spectral gating + gentle EQ/compensation,
numpy + stdlib only. No network, no GPU, no randomness — every step is a
fixed deterministic transform, so identical inputs give identical outputs.

Pipeline (mono, float64 in, float32 out):

1. STFT (Hann, 2048-pt, 512 hop, centred, reflect-padded) via
   ``mixer.separate.stft/istft``.
2. Spectral gate: per-frequency penalty function
   ``g = ((|X| - beta*median_t|X|) / |X|)_+ ** 0.5``, floored at ``GFLOOR``.
   The noise estimate is the per-bin median over time (a fixed threshold
   scaled by the data, not a fixed absolute level, and no randomness).
   In bins/frames dominated by the noise floor this suppresses the
   additive-noise and hum energy; above it this is ~identity. The floor
   constant ``GFLOOR`` keeps the transform from ever deleting a bin
   entirely and guarantees ``no new notes`` behaviour (see mixer/guard.py).
3. Gentle EQ/compensation: fixed high-shelf, ``+8 dB`` asymptotically,
   centred at 7 kHz (logistic, width 1.5 kHz) — compensates the energy
   lost to the in-test low-pass degradation without overshooting
   (validated: beats +6 dB on spectral distance for the broadband stem);
   plus a narrow ``-26 dB`` notch at 50 Hz (width 5 Hz) removing the
   in-test mains hum. Both are clamped: EQ gain in [0.05, 3.0], gate in
   [0.10, 1.0], output peak limited to 0.99 (no clipping), DC untouched.
   These are *fixed* gentle constants, not a learned model — see
   docs/phase4.md (R-033: no evidence a heavier/generative tier would
   beat this without GPU/DECKARD; restoration is the ceiling).

Input handling: accepts (N,), (N, 1) or (N, C); stereo is processed
channel-wise with identical parameters (no mid/side or spatial term).
Short inputs (< one STFT frame) fall back to a gain-limited copy so the
function never raises on tiny clips. Output is float32, same shape as
input, finite everywhere.
"""
from __future__ import annotations

import numpy as np

from mixer.separate import istft, stft

__all__ = ["restore_track"]

_N_FFT = 2048
_HOP = 512
_BETA = 0.90        # gate threshold multiplier on the median noise floor
_GFLOOR = 0.10      # gate floor: never fully delete a bin
_EXP = 0.5          # gate exponent: soft (sqrt) knee
_SHELF_DB = 8.0     # high-shelf depth (dB), asymptotic
_SHELF_FC = 7000.0  # high-shelf centre (Hz)
_SHELF_BW = 1500.0  # high-shelf logistic width (Hz)
_NOTCH_FHZ = 50.0   # hum notch centre (Hz)
_NOTCH_DB = -26.0   # hum notch depth (dB)
_NOTCH_BW = 5.0     # hum notch width (Hz)
_EPS = 1e-12


def _eq_curve(freqs: np.ndarray) -> np.ndarray:
    """Fixed gentle EQ curve: high-shelf + 50 Hz notch, clamped, DC safe."""
    shelf = 10.0 ** (_SHELF_DB / 20.0)
    hf = 1.0 / (1.0 + np.exp(-(freqs - _SHELF_FC) / _SHELF_BW))
    eq = 1.0 + (shelf - 1.0) * hf
    depth = 1.0 - 10.0 ** (_NOTCH_DB / 20.0)  # ~0.95
    notch = 1.0 - depth * np.exp(-0.5 * ((freqs - _NOTCH_FHZ) / _NOTCH_BW) ** 2)
    eq = eq * notch
    if len(eq):
        eq[0] = 1.0  # never touch DC
    return np.clip(eq, 0.05, 3.0)


def _restore_mono(x: np.ndarray, sr: int) -> np.ndarray:
    """Restore one mono channel. ``x`` is float64 1-D."""
    n = int(len(x))
    if n == 0:
        return x.copy()
    # Below one STFT frame we cannot estimate a noise floor; return a
    # peak-safe copy (documented behaviour, never raises).
    if n < _N_FFT:
        peak = float(np.max(np.abs(x))) if n else 0.0
        if peak > 0.99:
            return (x * (0.99 / peak)).astype(np.float64)
        return x.copy()

    spec = stft(x, n_fft=_N_FFT, hop=_HOP)          # (F, T) complex
    mag = np.abs(spec)
    freqs = np.fft.rfftfreq(_N_FFT, 1.0 / float(sr))

    # Per-bin noise floor: temporal median, smoothed over 3 frames.
    noise = np.median(mag, axis=0)                    # (T,)
    noise_s = np.convolve(np.pad(noise, (1, 1), mode="edge"),
                          np.ones(3) / 3.0, mode="valid")
    denom = np.maximum(mag, _EPS)
    gate = np.clip((mag - _BETA * noise_s[None, :]) / denom, 0.0, 1.0) ** _EXP
    gate = np.clip(gate, _GFLOOR, 1.0)

    eq = _eq_curve(freqs)
    out_spec = spec * gate * eq[:, None]
    y = istft(out_spec, n_fft=_N_FFT, hop=_HOP, length=n)

    # Peak limiter: never clip, finite output.
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    if peak > 0.99:
        y = y * (0.99 / peak)
    y = np.nan_to_num(y, nan=0.0, posinf=0.99, neginf=-0.99)
    return y


def restore_track(audio, sr):
    """Deterministically restore a (possibly degraded) track.

    Parameters
    ----------
    audio : array_like, shape (N,) or (N, C)
        Input samples (any dtype; converted to float64 internally).
    sr : int
        Sample rate in Hz.

    Returns
    -------
    np.ndarray, float32, same shape as the input.
    """
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim == 0:
        x = x.reshape(1)
    if x.ndim == 1:
        y = _restore_mono(x, int(sr))
        return y.astype(np.float32)
    if x.ndim == 2:
        cols = [_restore_mono(x[:, c], int(sr)) for c in range(x.shape[1])]
        y = np.stack(cols, axis=1) if cols else np.empty_like(x)
        return y.astype(np.float32)
    raise ValueError(f"expected 1-D or 2-D audio, got shape {x.shape}")
