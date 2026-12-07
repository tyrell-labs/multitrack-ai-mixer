"""Tiny deterministic restoration prototype (R-032).

``restore_track(audio, sr)``: Wiener-style spectral noise suppression, a
quiet-frame broadband gate, and a wide 50 Hz hum notch. numpy + stdlib
only. No network, no GPU, no randomness -- every step is a fixed
deterministic transform.

Pipeline (mono, float64 in, float32 out):

1. STFT (periodic Hann, 2048-pt, 512 hop, local implementation below).
2. Noise-floor estimate: low temporal percentile (10th) of the power
   spectrum per bin, lightly smoothed across frequency.
3. Wiener-style gain ``g = clip(1 - beta * noise / |X|^2, floor, 1)``.
   Floor 0.005 (not 0.04): at the measured 0.04 floor, residual white
   noise in clean's quiet gaps exceeded the guard's new-note threshold
   (pad: clean 10 ms-frame RMS ~0.010-0.015 vs restored ~0.051-0.053 in
   2 gap frames) -- a lower floor suppresses those gaps without
   measurably hurting SNR/distance on voiced content.
4. Quiet-frame gate (step 3b, measured fix for the pad new-note frames
   that remained at beta=1.0/floor=0.0005): one broadband gain per STFT
   frame from the *degraded* signal's own per-frame RMS.  The reference
   is the track's median frame RMS (p50); frames at or above
   ``_GATE_KNEE`` (0.5) of that reference keep gain 1, quieter frames are
   attenuated as ``(ratio/knee)**0.5`` down to ``_GATE_MIN`` (0.05).
   The pad gap frames sit at ratio ~0.17-0.19 of the pad median
   (0.33), so the gate gives them ~0.58-0.62 gain on top of the Wiener
   gain and brings their restored 10 ms RMS below the guard's new-note
   threshold, while voiced frames (ratio >= 0.5) are untouched.
5. Hum notch: raised-cosine band 35-65 Hz, -30 dB depth (wide enough to
   cover several STFT bins at 22050 Hz / 2048-pt, where one bin is 10.8 Hz).
6. Window-sum-normalised overlap-add inverse, peak limit 0.99.

Why no HF shelf: the previous +8 dB shelf above 4.5 kHz amplified the
white noise that sits above the 4.5 kHz low-pass degradation corner and
measurably *reduced* SNR-to-clean; a signal-presence-gated +4-6 dB shelf
still hurt in sweeps, so the shelf is omitted (measured, not assumed).

Sweep evidence (5 s/stem, 22050 Hz, synth seed 42, degradation seed 99;
see docs/phase4.md): beta in {1.0, 1.25} with floor in {0.005, 0.002,
0.0005} kept R-032 at 5/6 but left 2 (beta=1.0) or 1 (beta=1.25) pad
new-note frames; beta=1.5 dropped R-032 to 4/6; beta=1.75 reached
guard-ok but only 4/6. Only the quiet-frame gate (candidate c) gave
R-032 >= 5/6 *and* guard ok=True on all stems. Time-frequency gain
smoothing (candidate d) was not needed and was not adopted.
"""

from __future__ import annotations

import numpy as np

_N_FFT = 2048
_HOP = 512
_NOISE_Q = 10.0        # temporal percentile for the noise-floor estimate
_BETA = 1.0            # Wiener over-subtraction factor
_FLOOR = 0.005         # minimum spectral gain
_GATE_Q = 50.0         # percentile of degraded frame RMS used as gate reference
_GATE_KNEE = 0.5       # frame-RMS ratio at/above which the gate keeps gain 1
_GATE_EXP = 0.5        # gate attenuation exponent below the knee
_GATE_MIN = 0.05       # minimum gate gain (quietest frames)
_NOTCH_LO = 35.0       # Hz
_NOTCH_HI = 65.0       # Hz
_NOTCH_DB = -30.0
_NOTCH_RAMP = 12.0     # Hz raised-cosine edge width
_PEAK = 0.99


def _hann(n: int) -> np.ndarray:
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n) / n)


def _stft(x: np.ndarray) -> np.ndarray:
    win = _hann(_N_FFT)
    n = x.size
    n_frames = max(1, int(np.ceil((_HOP + n) / _HOP)))
    padded = np.zeros((n_frames - 1) * _HOP + _N_FFT)
    padded[_HOP:_HOP + n] = x
    idx = np.arange(_N_FFT)[None, :] + _HOP * np.arange(n_frames)[:, None]
    frames = padded[idx] * win[None, :]
    return np.fft.rfft(frames, n=_N_FFT, axis=1).T


def _istft(spec: np.ndarray, length: int) -> np.ndarray:
    """Overlap-add inverse normalised by the window-sum envelope.

    (``mixer.separate.istft`` does a raw overlap-add and measures ~1.98x
    gain on this configuration, so it is not used here.)
    """
    win = _hann(_N_FFT)
    frames = np.fft.irfft(spec.T, n=_N_FFT, axis=1)
    n_frames = spec.shape[1]
    out = np.zeros((n_frames - 1) * _HOP + _N_FFT)
    wss = np.zeros_like(out)
    for i in range(n_frames):
        out[i * _HOP:i * _HOP + _N_FFT] += frames[i] * win
        wss[i * _HOP:i * _HOP + _N_FFT] += win ** 2
    out = out[_HOP:_HOP + length]
    w = wss[_HOP:_HOP + length]
    return out / np.maximum(w, 1e-8)


def _smoothstep(a: float, b: float, f: np.ndarray) -> np.ndarray:
    t = np.clip((f - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _gate_gain(power: np.ndarray) -> np.ndarray:
    """One broadband gate gain per STFT frame, from the degraded signal.

    ``power`` is |X|^2 in the STFT domain; the per-frame RMS proxy is
    sqrt(mean power over bins).  Reference = median frame RMS (p50) of
    this track, so the gate is self-normalising per stem.
    """
    frame_rms = np.sqrt(np.mean(power, axis=0))
    ref = float(np.percentile(frame_rms, _GATE_Q)) if frame_rms.size else 0.0
    if ref <= 0.0 or not np.isfinite(ref):
        return np.ones(frame_rms.shape, dtype=np.float64)
    ratio = frame_rms / ref
    phi = np.ones_like(ratio)
    below = ratio < _GATE_KNEE
    phi[below] = np.maximum(_GATE_MIN, (ratio[below] / _GATE_KNEE) ** _GATE_EXP)
    return phi


def restore_track(audio: np.ndarray, sr: float) -> np.ndarray:
    """Restore a degraded mono track. Deterministic; float32, same length,
    peak <= 0.99, finite output."""
    x = np.asarray(audio, dtype=np.float64).ravel()
    n = x.size
    if n == 0:
        return np.zeros(0, dtype=np.float32)
    spec = _stft(x)
    power = np.abs(spec) ** 2
    noise = np.percentile(power, _NOISE_Q, axis=1, keepdims=True)
    noise = np.pad(noise, ((1, 1), (0, 0)), mode="edge")
    noise = (noise[:-2] + noise[1:-1] + noise[2:]) / 3.0
    gain = np.clip(1.0 - _BETA * noise / np.maximum(power, 1e-20), 0.0, 1.0)
    gain = np.clip(gain, _FLOOR, 1.0)
    gate = _gate_gain(power)  # per-frame, shape (n_frames,)
    freqs = np.fft.rfftfreq(_N_FFT, 1.0 / float(sr))
    depth = 1.0 - 10.0 ** (_NOTCH_DB / 20.0)
    inside = _smoothstep(_NOTCH_LO - _NOTCH_RAMP, _NOTCH_LO, freqs) * (
        1.0 - _smoothstep(_NOTCH_HI, _NOTCH_HI + _NOTCH_RAMP, freqs))
    notch = 1.0 - depth * inside
    y = _istft(spec * gain * notch[:, None] * gate[None, :], n)
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak > _PEAK:
        y = y * (_PEAK / peak)
    return np.nan_to_num(y.astype(np.float32))
