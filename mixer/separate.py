"""Deterministic source separation by log-frequency filtering with harmonic
refinement (R-013).

Scope and honesty
-----------------
This module separates a **mono mixture** into ``n_stems`` estimates using a
**static soft log-frequency Gaussian filterbank** (bandpass masks that divide the
spectrum between the stems). It is a deterministic, training-free baseline:

* no randomness, no seeded RNG, no learned weights, no NMF / clustering;
* estimates are a partition of the mixture: ``sum_i estimate_i == mixture``
  (exactly, up to float error) because the masks form a partition of unity and
  the inverse STFT is a raw overlap-add without window-sum normalisation.

Quality is measured with :func:`si_sdr` (scale-invariant SDR, dB) against known
ground truth. **Synthetic-mixture SI-SDR is not real-song ground truth**: the
numbers you get here come from labelled synthetic stems
(:mod:`mixer.synth`), not from free-licence songs. Real-song separation is out
of scope for this module (see docs/separation.md and DECISIONS.md).

Dependencies: numpy + stdlib only.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

#: Method tag written into manifests for outputs of this module.
METHOD = "logfreq-harmonic-refined"

#: Frozen filterbank defaults (rediscovered by a tiny probe, then frozen).
DEFAULT_N_FFT = 1024
DEFAULT_SIGMA_OCTAVES = 1.0
DEFAULT_F_MIN_RATIO = 0.006
DEFAULT_F_MAX_RATIO = 0.44

# Harmonic-mask refinement constants (R-013 quality pass).
_HARMONIC_WEIGHT = 0.4
_HARMONIC_TEMP = 0.5
_HARMONIC_SMOOTH_HALF = 4
_HARMONIC_SCALES = {1: 2.5, 2: 1.0, 3: 0.25, 4: 0.125}

__all__ = [
    "METHOD",
    "stft",
    "istft",
    "si_sdr",
    "log_frequency_filterbank",
    "harmonic_masks",
    "separate_mixture",
    "tag_separated",
]


# --------------------------------------------------------------------------- #
# STFT / inverse STFT (raw overlap-add, no window-sum normalisation)
# --------------------------------------------------------------------------- #
def _as_mono_float(x: np.ndarray, name: str = "x") -> np.ndarray:
    """Validate and return a finite 1-D float64 copy of ``x``."""
    arr = np.asarray(x)
    if arr.ndim == 2 and arr.shape[1] == 1:
        arr = arr[:, 0]
    if arr.ndim != 1:
        raise ValueError(f"{name} must be mono (1-D or (N,1)); got shape {arr.shape}")
    if arr.size == 0:
        raise ValueError(f"{name} must not be empty")
    out = np.asarray(arr, dtype=np.float64)
    if not np.all(np.isfinite(out)):
        raise ValueError(f"{name} contains non-finite values (NaN/inf)")
    return out


def _hann(n_fft: int) -> np.ndarray:
    """Periodic Hann analysis window (sums to 1.0 over hop = n_fft // 2)."""
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n_fft) / n_fft)


def stft(x: np.ndarray, n_fft: int = DEFAULT_N_FFT,
         hop: Optional[int] = None) -> np.ndarray:
    """Short-time Fourier transform with a periodic Hann window.

    Parameters
    ----------
    x : array_like
        Mono signal (1-D, or (N, 1)).
    n_fft : int
        FFT size, even and >= 2. Default 1024.
    hop : int, optional
        Hop size; defaults to ``n_fft // 2`` (Hann + 50 % overlap reconstructs
        exactly with a raw overlap-add inverse).

    Returns
    -------
    complex128 ndarray, shape ``(n_fft // 2 + 1, n_frames)``, frames
    left-aligned at ``frame * hop`` (the signal is zero-padded on the right).

    Raises
    ------
    ValueError
        If ``n_fft`` / ``hop`` are invalid, or the input is empty, non-finite
        or not mono.
    """
    n_fft = int(n_fft)
    if n_fft < 2 or n_fft % 2 != 0:
        raise ValueError(f"n_fft must be even and >= 2, got {n_fft}")
    hop = n_fft // 2 if hop is None else int(hop)
    if hop < 1 or hop > n_fft:
        raise ValueError(f"hop must be in 1..n_fft, got {hop}")
    sig = _as_mono_float(x)
    n = sig.size
    # ``hop`` leading zeros: the periodic Hann window is 0 at its first
    # sample, so without this pad the first ``hop`` samples are not covered by
    # a full window sum and cannot be reconstructed exactly.
    total = hop + n
    n_frames = max(1, int(math.ceil(total / hop)))
    padded = np.zeros((n_frames - 1) * hop + n_fft, dtype=np.float64)
    padded[hop:hop + n] = sig
    win = _hann(n_fft)
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n_frames)[:, None]
    frames = padded[idx] * win[None, :]
    return np.fft.rfft(frames, n=n_fft, axis=1).T


def istft(spec: np.ndarray, n_fft: int = DEFAULT_N_FFT,
          hop: Optional[int] = None, length: Optional[int] = None) -> np.ndarray:
    """Inverse STFT by **raw overlap-add** (no division by the window sum).

    With the default periodic Hann window and ``hop = n_fft // 2`` the window
    sums to exactly 1.0 per sample, so the raw overlap-add of the windowed
    inverse frames inverts :func:`stft` exactly. Dividing by the window norm
    instead (the usual ``wss`` correction) is *wrong* here: it amplifies the
    Hann zeros at frame edges and measurably destroys oracle-mask quality.

    Parameters
    ----------
    spec : ndarray
        Complex STFT of shape ``(n_fft // 2 + 1, n_frames)``.
    n_fft, hop : int
        Must match the analysis parameters.
    length : int, optional
        Crop the result to this many samples.

    Returns
    -------
    float64 ndarray of length ``(n_frames - 1) * hop + n_fft - hop``
    (or ``length``); the leading ``hop``-sample pad of :func:`stft` is dropped.
    """
    n_fft = int(n_fft)
    if n_fft < 2 or n_fft % 2 != 0:
        raise ValueError(f"n_fft must be even and >= 2, got {n_fft}")
    hop = n_fft // 2 if hop is None else int(hop)
    arr = np.asarray(spec)
    if arr.ndim != 2 or arr.shape[0] != n_fft // 2 + 1:
        raise ValueError(
            f"spec must have shape (n_fft // 2 + 1, n_frames) = "
            f"({n_fft // 2 + 1}, n_frames); got {arr.shape}")
    n_frames = arr.shape[1]
    if n_frames < 1:
        raise ValueError("spec must have at least one frame")
    # No synthesis window: the periodic Hann analysis window already sums to
    # 1.0 across hops, so plain overlap-add is the exact inverse.
    frames = np.fft.irfft(arr.T, n=n_fft, axis=1)
    out = np.zeros((n_frames - 1) * hop + n_fft, dtype=np.float64)
    for i in range(n_frames):  # small, explicit overlap-add
        out[i * hop:i * hop + n_fft] += frames[i]
    out = out[hop:]  # drop the leading hop-sample pad added by :func:`stft`
    if length is not None:
        length = int(length)
        if length < 0:
            raise ValueError(f"length must be >= 0, got {length}")
        out = out[:length]
    return out


# --------------------------------------------------------------------------- #
# Quality metric
# --------------------------------------------------------------------------- #
def si_sdr(estimate: np.ndarray, reference: np.ndarray) -> float:
    """Scale-invariant signal-to-distortion ratio in dB.

    ``alpha = <e, r> / <r, r>`` is fitted on the reference, then
    ``10 log10(||alpha r||^2 / ||e - alpha r||^2)``. The estimate may be any
    non-zero scale of the reference and still score ``+inf``.

    Returns ``+inf`` when the residual is exactly zero, ``-inf`` when the
    projection onto the reference is zero but the residual is not.

    Raises
    ------
    ValueError
        If the inputs are empty, non-mono, non-finite, or of different length.
    """
    est = _as_mono_float(estimate, "estimate")
    ref = _as_mono_float(reference, "reference")
    if est.size != ref.size:
        raise ValueError(f"length mismatch: estimate {est.size} vs reference {ref.size}")
    denom = float(np.dot(ref, ref))
    num_proj = float(np.dot(est, ref))
    if denom <= 0.0:
        raise ValueError("reference is all zeros; SI-SDR is undefined")
    alpha = num_proj / denom
    target = alpha * ref
    residual = est - target
    num = float(np.dot(target, target))
    den = float(np.dot(residual, residual))
    if num <= 0.0:
        return float("-inf")
    if den <= 0.0:
        return float("inf")
    return float(10.0 * np.log10(num / den))


# --------------------------------------------------------------------------- #
# Filterbank
# --------------------------------------------------------------------------- #
def _freqs(sr: int, n_fft: int) -> np.ndarray:
    return np.fft.rfftfreq(n_fft, d=1.0 / sr)



def _coerce_n_stems(value) -> int:
    """Validate/coerce ``n_stems``.

    Accepted: ``int`` (incl. numpy integers) and int-like floats such as
    ``6.0`` (documented, coerced to ``int``). Rejected with ``ValueError``:
    ``bool`` (a subclass of ``int`` but not a stem count), floats with a
    fractional part (e.g. ``6.5`` — previously silently truncated by
    ``int()``), strings and other types.
    """
    if isinstance(value, bool):
        raise ValueError(f"n_stems must be an integer, got bool {value!r}")
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return int(value)
    raise ValueError(
        f"n_stems must be an integer (or int-like float such as 6.0), got {value!r}"
    )


def _centres(n_stems: int, sr: int, f_min_ratio: float, f_max_ratio: float) -> np.ndarray:
    """Geometric (equal-ratio) band centres in Hz, ``n_stems`` of them."""
    n_stems = _coerce_n_stems(n_stems)
    if n_stems < 1:
        raise ValueError(f"n_stems must be >= 1, got {n_stems}")
    nyq = sr / 2.0
    f_lo = f_min_ratio * sr
    f_hi = f_max_ratio * sr
    if not (0.0 < f_lo < f_hi <= nyq):
        raise ValueError(
            f"need 0 < f_min_ratio * sr < f_max_ratio * sr <= Nyquist; got "
            f"{f_lo:.2f} Hz .. {f_hi:.2f} Hz for sr={sr}")
    if n_stems == 1:
        return np.array([math.sqrt(f_lo * f_hi)], dtype=np.float64)
    return np.geomspace(f_lo, f_hi, n_stems)


def log_frequency_filterbank(n_stems: int, sr: int, n_fft: int = DEFAULT_N_FFT,
                             sigma_octaves: float = DEFAULT_SIGMA_OCTAVES,
                             f_min_ratio: float = DEFAULT_F_MIN_RATIO,
                             f_max_ratio: float = DEFAULT_F_MAX_RATIO,
                             ) -> np.ndarray:
    """Static soft Gaussian filterbank on a log-frequency axis.

    Each row is a Gaussian ``exp(-0.5 * (log2(f / f_c) / sigma)^2)`` evaluated
    at the DFT bin frequencies, then the rows are normalised so that they sum to
    1 at every bin (a partition of unity). Consequently the induced TF masks
    ``w_i / sum_j w_j`` split the mixture between the stems without changing its
    total energy.

    Parameters
    ----------
    n_stems : int
        Number of bands / stems (any value >= 1, not only 6).
    sr : int
        Sample rate in Hz (positive int).
    n_fft : int
        FFT size used for :func:`stft`.
    sigma_octaves : float
        Gaussian width in octaves; must be > 0.
    f_min_ratio, f_max_ratio : float
        Lowest/highest band centre as a fraction of ``sr`` (frozen defaults).

    Returns
    -------
    float64 ndarray ``(n_stems, n_fft // 2 + 1)``; each column sums to 1
    (the DC bin is left at 0).

    Raises
    ------
    ValueError
        For invalid ``sr``, ``n_fft``, ``n_stems``, ``sigma_octaves`` or ratios.
    """
    sr = int(sr)
    n_fft = int(n_fft)
    n_stems = _coerce_n_stems(n_stems)
    if sr <= 0:
        raise ValueError(f"sr must be a positive int, got {sr}")
    if n_fft < 2 or n_fft % 2 != 0:
        raise ValueError(f"n_fft must be even and >= 2, got {n_fft}")
    sigma = float(sigma_octaves)
    if not sigma > 0.0:
        raise ValueError(f"sigma_octaves must be > 0, got {sigma_octaves}")
    freqs = _freqs(sr, n_fft)
    centres = _centres(n_stems, sr, float(f_min_ratio), float(f_max_ratio))
    weights = np.zeros((n_stems, freqs.size), dtype=np.float64)
    weights[0, 0] = 1.0  # DC is not on the log axis: assign it to the lowest band
    positive = freqs > 0.0
    log_ratio = np.log2(freqs[positive][None, :] / centres[:, None])
    weights[:, positive] = np.exp(-0.5 * (log_ratio / sigma) ** 2)
    col = weights.sum(axis=0)
    col[col <= 0.0] = 1.0
    return weights / col[None, :]


# --------------------------------------------------------------------------- #
# Separation
# --------------------------------------------------------------------------- #
def _smooth_time(weights: np.ndarray, half: int) -> np.ndarray:
    """Moving-average smoothing along the time axis, then renormalise."""
    n = weights.shape[0]
    out = np.zeros_like(weights)
    for t in range(weights.shape[2]):
        lo = max(0, t - half)
        hi = min(weights.shape[2], t + half + 1)
        out[:, :, t] = weights[:, :, lo:hi].mean(axis=2)
    return out / (out.sum(axis=0, keepdims=True) + 1e-12)


def harmonic_masks(mixture_spec: np.ndarray, sr: int, n_stems: int = 6, *,
                   n_fft: int = DEFAULT_N_FFT,
                   sigma_octaves: float = DEFAULT_SIGMA_OCTAVES,
                   f_min_ratio: float = DEFAULT_F_MIN_RATIO,
                   f_max_ratio: float = DEFAULT_F_MAX_RATIO,
                   weight: float = _HARMONIC_WEIGHT,
                   temperature: float = _HARMONIC_TEMP,
                   smooth_half: int = _HARMONIC_SMOOTH_HALF,
                   scales: Optional[Dict[int, float]] = None) -> np.ndarray:
    """Time-frequency masks: static log-frequency prior + harmonic evidence.

    The harmonic term scores each time-frequency bin by comparing its local
    magnitude against a comb of four harmonics (fundamental weighted heaviest)
    placed at each stem centre. The softmax (with ``temperature``) turns those
    scores into a per-bin posterior; mixing it with the static filterbank
    prior (``weight`` = harmonic fraction) and smoothing over ``smooth_half``
    frames gives the final masks. Full reconstruction by mask multiplication
    is exact: masks sum to 1 per time-frequency bin (DC stays at 0 via the
    prior, so tiny correction handled by renormalisation).

    Returns ``(n_stems, n_fft//2+1, n_frames)`` masks summing to 1 exactly.
    """
    spec = np.asarray(mixture_spec)
    if spec.ndim != 2 or spec.shape[0] != n_fft // 2 + 1:
        raise ValueError("mixture_spec must have shape (n_fft//2 + 1, n_frames)")
    mag = np.abs(spec)
    if not np.all(np.isfinite(mag)):
        raise ValueError("mixture_spec contains non-finite values")
    if not 0.0 <= weight <= 1.0:
        raise ValueError("weight must lie in [0, 1]")
    if temperature <= 0.0:
        raise ValueError("temperature must be positive")
    if scales is None:
        scales = dict(_HARMONIC_SCALES)
    freqs = _freqs(sr, n_fft)
    centres = _centres(n_stems, sr, f_min_ratio, f_max_ratio)
    fb = log_frequency_filterbank(n_stems, sr, n_fft=n_fft, sigma_octaves=sigma_octaves,
                                  f_min_ratio=f_min_ratio, f_max_ratio=f_max_ratio)
    prior = fb[:, :, None] * np.ones((1, 1, mag.shape[1]), dtype=np.float64)
    bin_width = float(sr) / float(n_fft)
    scores = np.zeros_like(prior)
    for i, c in enumerate(centres):
        kern = np.zeros(mag.shape[0], dtype=np.float64)
        for h, sc in scales.items():
            idx = int(round(h * c / bin_width))
            sg = 1 if idx < 40 else 2
            lo, hi = max(0, idx - sg), min(mag.shape[0], idx + sg + 1)
            if idx < mag.shape[0]:
                kern[lo:hi] += (1.0 / h) * float(sc)
        scores[i] = kern[:, None] * mag
    centred = scores - scores.mean(axis=0, keepdims=True)
    evidence = np.exp(np.clip(temperature * centred, -6.0, 6.0))
    evidence /= (evidence.sum(axis=0, keepdims=True) + 1e-12)
    mixed = (1.0 - weight) * prior + weight * evidence
    # exact reconstruction: renormalise (DC gets 0 base; keep it 0 if prior is 0
    # there and evidence must not add DC mass)
    dc = mixed[:, 0, :]
    mixed[:, 0, :] = prior[:, 0, :]  # DC reconstructs exactly via prior (=0)
    mixed = _smooth_time(mixed, int(smooth_half)) if smooth_half else mixed
    mixed[:, 0, :] = prior[:, 0, :]
    mixed = mixed / (mixed.sum(axis=0, keepdims=True) + 1e-12)
    mixed[:, 0, :] = prior[:, 0, :]
    return mixed


def separate_mixture(mixture: np.ndarray, sr: int, n_stems: int = 6, *,
                     n_fft: int = DEFAULT_N_FFT, hop: Optional[int] = None,
                     sigma_octaves: float = DEFAULT_SIGMA_OCTAVES,
                     f_min_ratio: float = DEFAULT_F_MIN_RATIO,
                     f_max_ratio: float = DEFAULT_F_MAX_RATIO,
                     references: Optional[Sequence[np.ndarray]] = None,
                     labelled: bool = True) -> Dict[str, Any]:
    """Split a mono mixture into ``n_stems`` soft-masked estimates.

    Deterministic and training-free: STFT, multiply by the harmonic-refined
    masks from :func:`harmonic_masks` (log-frequency Gaussian prior blended
    with per-bin harmonic evidence; still a partition of unity, so the
    estimates sum back to the mixture), inverse STFT each masked spectrum
    with the raw overlap-add inverse.

    Parameters
    ----------
    mixture : array_like
        Mono mixture, 1-D (or (N, 1)), finite, at least ``n_fft`` samples.
    sr : int
        Sample rate in Hz.
    n_stems : int
        Number of estimates (>= 1; ``6`` matches :data:`mixer.synth.INSTRUMENTS`).
        Int-like floats (e.g. ``6.0``) are accepted and coerced; ``bool`` and
        fractional floats (e.g. ``6.5``) raise ``ValueError``.
    n_fft, hop, sigma_octaves, f_min_ratio, f_max_ratio :
        Filterbank / STFT parameters (frozen defaults).
    references : sequence of array_like, optional
        Ground-truth stems, in any order, when available. Each is matched to the
        estimate with the highest SI-SDR (greedy, deterministic).
    labelled : bool
        When True (default) the returned dict is a manifest entry produced by
        :func:`tag_separated` and carries ``label='separated'``.

    Returns
    -------
    dict
        ``{"estimates": (n_stems, N) float32, "sample_rate": int,
        "n_stems": int, ...}`` — see :func:`tag_separated` for the labelling
        fields, including ``si_sdr_db`` per stem when ``references`` is given.

    Raises
    ------
    ValueError
        If ``n_stems`` is invalid, ``sr`` is not positive, the mixture is empty,
        non-finite or shorter than ``n_fft``, the mixture is not long enough for
        the requested FFT, or ``references`` has the wrong length / lengths.
    """
    sr = int(sr)
    if sr <= 0:
        raise ValueError(f"sr must be a positive int, got {sr}")
    n_fft = int(n_fft)
    sig = _as_mono_float(mixture, "mixture")
    if sig.size < n_fft:
        raise ValueError(
            f"mixture too short for n_fft={n_fft}: got {sig.size} samples "
            f"({sig.size / sr:.3f} s)")
    n_stems = _coerce_n_stems(n_stems)
    spec = stft(sig, n_fft=n_fft, hop=hop)
    masks = harmonic_masks(
        spec, sr, n_stems, n_fft=n_fft, sigma_octaves=sigma_octaves,
        f_min_ratio=f_min_ratio, f_max_ratio=f_max_ratio)
    estimates = np.empty((n_stems, sig.size), dtype=np.float64)
    for i in range(n_stems):
        estimates[i] = istft(spec * masks[i][:, None], n_fft=n_fft,
                             hop=hop, length=sig.size)

    refs: Optional[List[np.ndarray]] = None
    if references is not None:
        refs = [_as_mono_float(r, "reference") for r in references]
        if len(refs) == 0:
            raise ValueError("references must not be empty when supplied")
        for j, r in enumerate(refs):
            if r.size != sig.size:
                raise ValueError(
                    f"references[{j}] has {r.size} samples, expected {sig.size}")

    entry = tag_separated(
        estimates, sr, method=METHOD, references=refs,
        params={"n_fft": n_fft, "hop": (n_fft // 2 if hop is None else int(hop)),
                "sigma_octaves": float(sigma_octaves),
                "f_min_ratio": float(f_min_ratio),
                "f_max_ratio": float(f_max_ratio),
                "centres_hz": [float(c) for c in
                               _centres(n_stems, sr, float(f_min_ratio),
                                        float(f_max_ratio))]})
    result: Dict[str, Any] = {"estimates": estimates.astype(np.float32)}
    result.update(entry)
    if not labelled:
        result.pop("kind", None)
    return result


def tag_separated(estimates: np.ndarray, sr: int, *, method: str = METHOD,
                  references: Optional[Sequence[np.ndarray]] = None,
                  params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build the manifest entry that labels outputs as ``'separated'``.

    Parameters
    ----------
    estimates : array_like
        ``(n_stems, N)`` or ``(N,)`` array of estimates.
    sr : int
        Sample rate in Hz.
    method : str
        Method tag, e.g. :data:`METHOD`.
    references : sequence of array_like, optional
        Ground-truth stems (same length as the estimates). They are matched
        greedily by SI-SDR: the first reference keeps the estimate with the
        highest score against it, then the next reference takes the best of the
        remaining estimates, and so on. Keys of ``si_sdr_db`` are
        ``"stem0".."stemN-1"`` (estimate index) with the matched ``reference``
        index recorded in ``matched_reference``.
    params : dict, optional
        Extra fields (filterbank parameters) merged into the entry.

    Returns
    -------
    dict with ``kind='separated'``, ``label='separated'``, ``method``,
    ``sample_rate``, ``n_stems``, ``n_samples``, ``si_sdr_db`` (list or None),
    ``matched_reference`` (list or None), ``mean_si_sdr_db``, ``min_si_sdr_db``
    and any ``params``.

    Raises
    ------
    ValueError
        If nothing sensible is passed: bad ``sr``/``n_stems``, empty or
        non-finite estimates, or a number of references different from the
        number of estimates.
    """
    sr = int(sr)
    if sr <= 0:
        raise ValueError(f"sr must be a positive int, got {sr}")
    est = np.asarray(estimates, dtype=np.float64)
    if est.ndim == 1:
        est = est[None, :]
    if est.ndim != 2 or est.shape[0] < 1 or est.shape[1] < 1:
        raise ValueError(
            f"estimates must be (n_stems, N) with n_stems, N >= 1; got {est.shape}")
    if not np.all(np.isfinite(est)):
        raise ValueError("estimates contain non-finite values (NaN/inf)")
    n_stems, n_samples = int(est.shape[0]), int(est.shape[1])
    entry: Dict[str, Any] = {
        "kind": "separated",
        "label": "separated",
        "method": str(method),
        "sample_rate": sr,
        "n_stems": n_stems,
        "n_samples": n_samples,
        "si_sdr_db": None,
        "mean_si_sdr_db": None,
        "min_si_sdr_db": None,
        "matched_reference": None,
    }
    if params:
        entry.update(params)
    if references is not None:
        refs = [_as_mono_float(r, "reference") for r in references]
        if len(refs) != n_stems:
            raise ValueError(
                f"got {len(refs)} references for {n_stems} estimates; "
                "supply one reference per estimate or none")
        for j, r in enumerate(refs):
            if r.size != n_samples:
                raise ValueError(
                    f"references[{j}] has {r.size} samples, expected {n_samples}")
        remaining = list(range(n_stems))
        matched = [-1] * n_stems
        scores: List[float] = [float("nan")] * n_stems
        for r_idx, ref in enumerate(refs):
            best_i, best_v = remaining[0], float("-inf")
            for i_idx in remaining:
                v = si_sdr(est[i_idx], ref)
                if v > best_v:
                    best_i, best_v = i_idx, v
            matched[best_i] = r_idx
            scores[best_i] = float(best_v)
            remaining.remove(best_i)
        entry["matched_reference"] = matched
        entry["si_sdr_db"] = [
            round(float(s), 4) if math.isfinite(s) else ("inf" if s > 0 else "-inf")
            for s in scores]
        finite = [float(s) for s in scores if math.isfinite(s)]
        entry["mean_si_sdr_db"] = round(float(np.mean(finite)), 4) if finite else None
        entry["min_si_sdr_db"] = round(float(np.min(finite)), 4) if finite else None
    return entry
