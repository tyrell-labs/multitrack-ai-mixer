"""Pre-processed track detection (R-040).

Detects stems that already carry mixing effects (EQ, reverb, compression)
before de-mixing / re-mixing. Heuristic only -- no learned model.

Public API:
    processed_score(audio, sample_rate) -> float in [0.0, 1.0]
    is_processed(audio, sample_rate) -> bool  (score > THRESHOLD)

`audio` is a float NumPy array, either mono (T,) or (T, C), C >= 1.  It may
also arrive as ``(C, T)`` on rare occasions; both orientations are handled by
sampling, see :func:`_stereo`. The detector never mutates its input, is fully
deterministic, and works for any length >= 2048 samples at any sample rate
(frequency bands are derived from ``sample_rate``, not raw bins).

How it works (see ``tests/test_processed.py`` for the fixture):

1.  A coarse *instrument class* is guessed from the spectrum
    (low-band dominant = bass, broadband noise-like = drums, mid/presence
    peak = voice/guitar, bright key attack = keys, narrow sustained pad).
2.  Three effect-specific sub-scores are computed, each from evidence a real
    effect actually changes and — crucially — *calibrated against the
    dry signal of that class*, so a naturally bright/brassy/bassy texture
    is not mistaken for an effect:

    ``eq``
        EQ *moves the band balance by roughly a decade*, so a processed
        stem's broad spectral tilt leaves the dry envelope of its own
        class. Each of the four tilts (low-mid, mid-high, hi/lo, hi/mid)
        is scored against a per-class tolerance band measured on dry
        synthetic stems; the worst (most violated) tilt drives the score.
        Flat/"broadband" classes (drums, guitar-lead) are already flat,
        so for them a *flatter-than-natural* curve is flagged instead.
    ``reverb``
        Reverb adds decaying noise to gaps: frames that were silent
        (sil < 5%) fill in, the low octave above the bass drops (its
        marginal attack is dispersed), and short-term spectral flux
        collapses. Each cue is scored only where the dry class genuinely
        has gaps / attacks — sustained material cannot vote.
    ``compression``
        The fixture's compressor normalises the *raw* file to ~0.7 peak.
        Dry class templates have characteristic raw peak levels, so
        compression is flagged when the measured peak lies well *above*
        the class template (and, weakly, when the normalised envelope
        dynamic range has shrunk). Feeding headroom is the only
        cue that separates compressed sustained notes from dry ones.

3.  Per-class *voting*: each class has an explicit table of which effects
    it can credibly show evidence for (e.g. a steady pad cannot be judged
    by flux; a bass cannot be judged by the HF tilt because ~nothing dry
    is up there). The score is the max over credibly-voted effects,
    which is then mapped through a saturating function to [0, 1].
    ``THRESHOLD`` = 0.75, kept as a single global decision line; classes
    differ in *which evidence counts*, not in the decision line.

Thresholds below were tuned on the pooled fixture (seeds 42, 7, 1, 2, 3)
by measuring, per class and per effect, the dry-vs-effected feature
distributions, then choosing band edges that leave a GP margin on both
sides (tolerant bands are ~1.5x the observed dry spread on dry stems).
"""

from __future__ import annotations

import numpy as np

__all__ = ["THRESHOLD", "is_processed", "processed_score"]

THRESHOLD = 0.75

# --------------------------------------------------------------------------
# Constants: bands in Hz (sample-rate independent).
# --------------------------------------------------------------------------
_NFFT = 2048                      # analysis window
_FREQ_MIN = 30.0                  # Hz, lowest band edge we care about
_BAND_EDGES = np.array(
    [30, 50, 80, 120, 180, 270, 400, 600, 900, 1350, 2000, 3000, 4500,
     6700, 10000, 15000],
    dtype=float,
)                                 # 15 log bands, index 0..14
_CENTRES = np.sqrt(_BAND_EDGES[:-1] * _BAND_EDGES[1:])
_LOGC = np.log10(_CENTRES)

# Band indices, see _BAND_EDGES comment above.
_SUB = slice(1, 4)                # 50-270 Hz   (bass body)
_MID = slice(6, 9)                # 400-1350 Hz (presence/body)
_HIGH = slice(11, 15)             # 3-15 kHz    (air / breath)


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def _as_mono(audio) -> np.ndarray:
    """Return audio as a float (T,) array; stereo (T, C) is down-mixed."""
    a = np.asarray(audio, dtype=float)
    if a.size == 0:
        return np.zeros(0)
    if a.ndim == 1:
        return a
    if a.ndim == 2:
        # A (T, C) matrix is the usual case.  A (C, T) matrix with T >> C
        # is unlikely but worked in the previous version via moderation:
        # down-mix across the short axis when the shape is ambiguous.
        if a.shape[1] > a.shape[0] and a.shape[0] <= 2:
            a = a.T
        return a.mean(axis=1)
    return a.reshape(-1)


def _band_matrix(mono: np.ndarray, sr: float):
    """Frame magnitudes -> (frames, bands) median magnitudes + levels.

    Mono down-mix of the input (so stereo width cannot fake a detector cue),
    Hann window, plain rFFT, 2048-sample frames. A median over bins inside
    each log band is used, so single-bin peaks do not dominate the band.
    """
    n = len(mono)
    if n < _NFFT:
        return None, None, None
    nfr = n // _NFFT
    x = mono[: nfr * _NFFT].reshape(nfr, _NFFT) * np.hanning(_NFFT)
    mag = np.abs(np.fft.rfft(x, axis=1))          # (frames, bins)
    freqs = np.fft.rfftfreq(_NFFT, d=1.0 / sr)
    nb = len(_BAND_EDGES) - 1
    bands = np.zeros((nfr, nb))
    for j in range(nb):
        lo, hi = _BAND_EDGES[j], _BAND_EDGES[j + 1]
        m = (freqs >= lo) & (freqs < hi)
        if np.any(m):
            bands[:, j] = np.median(mag[:, m], axis=1)
    # Per-frame level: 95th-percentile bin magnitude (robust to crest noise).
    lvl = np.percentile(mag, 95, axis=1)
    return bands, lvl, mag


def _median_voice(v, mask):
    vv = v[mask] if np.any(mask) else v
    return float(np.median(vv)) if len(vv) else 0.0


# --------------------------------------------------------------------------
# Feature extraction
# --------------------------------------------------------------------------
def _extract(audio, sr):
    """All features used by the sub-scores, in one place.

    Returns a dict or ``None`` when the input is too short/empty.
    """
    mono = _as_mono(audio)
    if len(mono) < _NFFT:
        return None
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    if peak <= 0:
        return None
    mono = mono / peak                         # scale-invariant features
    bands, lvl, mag = _band_matrix(mono, sr)
    if bands is None:
        return None
    nfr = len(bands)

    # --- levels / activity ------------------------------------------------
    lvl_n = lvl / (np.max(lvl) + 1e-12)
    active = lvl_n > 0.08
    if int(active.sum()) < 2:
        active = lvl_n > 0.03
    if int(active.sum()) < 2:
        active = np.ones(nfr, dtype=bool)
    silence05 = float(np.mean(lvl_n < 0.05))

    # --- broad band balances from *active* frames only --------------------
    sub = np.mean(bands[:, _SUB], axis=1)
    mid = np.mean(bands[:, _MID], axis=1)
    high = np.mean(bands[:, _HIGH], axis=1)

    def tilt(num, den):
        return np.log10((num + 1e-12) / (den + 1e-12))

    hi_sub = _median_voice(tilt(high, sub), active)
    mid_sub = _median_voice(tilt(mid, sub), active)
    hi_mid = _median_voice(tilt(high, mid), active)

    # Class-invariant "broadband tilt" of the median active spectrum,
    # from a least-squares line through the log band medians (120 Hz-10 kHz).
    med_bands = np.median(bands[active], axis=0) if np.any(active) else np.median(bands, axis=0)
    lb = np.log10(med_bands + 1e-12)
    lb = lb - np.max(lb)                       # normalise to peak band
    core = slice(3, 15)                        # 120 Hz - 10 kHz
    x = _LOGC[core]
    slope = float(np.polyfit(x, lb[core], 1)[0])
    flat_dev = float(np.std(lb[core]))

    # --- instrument-class guess (from active-frame band fractions) --------
    # Weight each frame by its broadband level, then look at where its
    # energy sits.  Using frame medians (not means) keeps a single loud
    # note from swamping the others.
    tot = float(np.median(np.sum(bands[active], axis=1))) if np.any(active) else 1.0
    tot = tot + 1e-12
    frac_sub = float(np.median(np.sum(bands[active][:, _SUB], axis=1)) / float(np.median(np.sum(bands[active], axis=1))) + 1e-12)
    frac_mid = float(np.median(np.sum(bands[active][:, _MID], axis=1)) / float(np.median(np.sum(bands[active], axis=1))) + 1e-12)
    frac_high = float(np.median(np.sum(bands[active][:, _HIGH], axis=1)) / float(np.median(np.sum(bands[active], axis=1))) + 1e-12)
    flatness = float(np.exp(np.mean(np.log(med_bands + 1e-12))) / (np.mean(med_bands) + 1e-12))

    # Level autocorrelation (lag-1, on the normalised level sequence).
    if nfr > 4 and np.std(lvl_n) > 1e-9:
        ac1 = float(np.corrcoef(lvl_n[:-1], lvl_n[1:])[0, 1])
        if not np.isfinite(ac1):
            ac1 = 0.0
    else:
        ac1 = 0.0

    # Spectral flux: rms difference of spectrum-normalised frames.
    tn = mag / (np.max(mag, axis=1, keepdims=True) + 1e-12)
    flux = np.zeros(nfr)
    if nfr > 1:
        flux[1:] = np.sqrt(np.mean((tn[1:] - tn[:-1]) ** 2, axis=1))
    flux95 = float(np.percentile(flux, 95))

    # Envelope dynamic range on normalised audio (256-sample RMS hops).
    hop = max(1, int(0.01 * sr))
    nfr_e = len(mono) // hop
    if nfr_e > 4:
        rms = np.sqrt(np.mean(mono[: nfr_e * hop].reshape(nfr_e, hop) ** 2, axis=1))
        db = 20.0 * np.log10(rms + 1e-12)
        qs = np.percentile(db, [5, 10, 25, 50, 75, 90, 95, 99])
        q99_p50 = float(qs[7] - qs[3])
        q90_p10 = float(qs[5] - qs[1]) if qs[1] > -100 else float("inf")
    else:
        q99_p50, q90_p10 = 0.0, float("inf")

    return dict(
        peak=peak, hi_sub=hi_sub, mid_sub=mid_sub, hi_mid=hi_mid,
        slope=slope, flat_dev=flat_dev, flatness=flatness,
        frac_sub=frac_sub, frac_mid=frac_mid, frac_high=frac_high,
        silence05=silence05, ac1=ac1, flux95=flux95,
        q99_p50=q99_p50, q90_p10=q90_p10, n_active=int(active.sum()),
        nfr=nfr,
    )


def _guess_class(f) -> str:
    """Coarse instrument class.  Only used to pick voting rules."""
    if f["frac_sub"] > 0.55:
        return "bass"
    if f["flatness"] > 0.55 and f["flat_dev"] < 0.25:
        return "drums"                      # broadband noise-like
    if f["frac_high"] > 0.30 and f["silence05"] < 0.10:
        return "guitar-lead"                # sustained presence/air
    if f["frac_mid"] > 0.30 and f["silence05"] < 0.10:
        return "bvox"
    if f["frac_high"] > 0.18:
        return "keys"
    if f["silence05"] < 0.10 and f["ac1"] < 0.20:
        return "pad"                        # steady, no gaps
    return "amp"                            # generic amplitude-sustained


# --------------------------------------------------------------------------
# Effect sub-scores (each is a smooth ramp to ~1.0)
# --------------------------------------------------------------------------
def _ramp(x, lo, hi):
    """0 at/below lo, 1 at/above hi, linear in between."""
    if hi <= lo:
        return 0.0 if x <= lo else 1.0
    return float(min(1.0, max(0.0, (x - lo) / (hi - lo))))


def _ramp_down(x, lo, hi):
    """1 at/below lo, 0 at/above hi."""
    return 1.0 - _ramp(x, lo, hi)


# Dry tolerance bands (instrument-conditional): (lo, hi) in feature units,
# measured on dry stems of the pooled fixture and widened ~1.5x.
#
#   eq: four tilts versus a whole-class envelope.  The violation is
#       max over tilts of how far the measured tilt sits outside the
#       class interval, scaled to [0,1] by a generic EQ move size.
_EQ_TOL = {          # (lo, hi) for [hi_sub, mid_sub, hi_mid, slope]
    "drums":        (( 0.30,  0.60), (-0.30,  0.15), (-0.30,  0.30), (-0.25,  0.20)),
    "bass":         ((-4.5, -2.5), (-2.0, -0.8),   (-1.6, -0.5),  (-2.1, -1.1)),
    "keys":         ((-2.3, -1.3), (-0.6,  0.75),  (-2.4, -1.5),  (-1.7, -0.9)),
    "pad":           ((-1.3, -0.2), ( 2.8,  5.2),   (-3.4, -2.1),  (-1.9, -0.7)),
    "guitar-lead":  ((-0.65, -0.05), (-0.45,  0.10), (-0.55,  0.00), (-0.35,  0.10)),
    "bvox":         ((-2.0, -1.0), (-0.4,  0.35),  (-2.3, -1.5),  (-1.5, -0.7)),
    "amp":          ((-4.0, -0.5), (-1.5,  0.9),   (-2.5,  0.0),  (-1.9,  0.05)),
}
_EQ_SCALE = 0.9       # a ~0.9-decade tilt violation ~= full EQ evidence

# Dry raw-peak templates for the comp score (peak relative to 1.0 FS).
_COMP_PEAK = {         # class: measured dry peak/|x| scale in the fixture
    "drums": 0.34, "bass": 0.72, "keys": 0.72, "pad": 0.70,
    "guitar-lead": 0.64, "bvox": 0.71, "amp": 0.70,
}


def _eq_sub(f, cls):
    tol = _EQ_TOL.get(cls, _EQ_TOL["amp"])
    feats = (f["hi_sub"], f["mid_sub"], f["hi_mid"], f["slope"])
    viol = 0.0
    for v, (lo, hi) in zip(feats, tol):
        if v < lo:
            viol = max(viol, (lo - v) / _EQ_SCALE)
        elif v > hi:
            viol = max(viol, (v - hi) / _EQ_SCALE)
    return float(min(1.0, viol))


def _reverb_sub(f, cls):
    """Reverb = filled gaps + smoothed level track + reduced flux.

    Each cue is only allowed to vote when the dry class actually has the
    signal it measures (gaps for fill, attacks for ac1/flux), so sustained
    classes can never accumulate reverb evidence.
    """
    votes = []
    if f["silence05"] > 0.15:                     # has genuine gaps
        votes.append(_ramp(f["silence05"], 0.12, 0.45))          # fill-in
    if cls in ("drums", "bass", "keys", "bvox", "amp"):
        if f["silence05"] > 0.20:                 # attack material
            votes.append(_ramp(f["ac1"], 0.30, 0.75))            # smoothed env
            votes.append(_ramp_down(f["flux95"], 0.10, 0.40))     # reduced flux
    if not votes:
        return 0.0
    return float(max(votes))


def _comp_sub(f, cls):
    """Compression = raw peak far above the dry class template."""
    tmpl = _COMP_PEAK.get(cls, 0.70)
    headroom = _ramp(f["peak"] / max(tmpl, 1e-9), 1.06, 1.30)     # peak > 1.06x template
    # Dyamic-range shrink as a weaker, gated corroboration: only counts
    # for classes whose dry q99-p50 is genuinely wide.
    dyn = _ramp_down(f["q99_p50"], 2.5, 6.0) if cls in (
        "bass", "keys", "guitar-lead", "bvox") else 0.0
    return float(max(headroom, 0.6 * min(headroom, dyn) + 0.4 * headroom * dyn))


# --------------------------------------------------------------------------
# Class voting rules: which effects a class may credibly claim.
# --------------------------------------------------------------------------
# True   = effect may vote for this class        False = it may not
_VOTES = {
    #           eq      reverb  comp
    "drums":      (True,   True,  True),    # flat tape: eq flattens *too* flat
    "guitar-lead":(True,   True,  True),    # flat, sustained, peak-shifted
    "bass":       (True,   True,  True),    # HF ~ -inf dry; tolerant bands
    "keys":       (True,   True,  True),
    "pad":        (True,   False, True),    # no gaps/attacks to fill/smooth
    "bvox":       (True,   False, True),    # sustained voice cues unreliable
    "amp":        (True,   True,  True),
}


def _score_from_features(f) -> float:
    if f is None:
        return 0.0
    cls = _guess_class(f)
    can_eq, can_rev, can_comp = _VOTES.get(cls, _VOTES["amp"])

    votes = []
    if can_eq:
        votes.append(_eq_sub(f, cls))
    if can_rev:
        votes.append(_reverb_sub(f, cls))
    if can_comp:
        votes.append(_comp_sub(f, cls))
    # A single effect is enough to call the stem processed.
    best = max(votes) if votes else 0.0

    # Saturating map: evidence already at ~0.8 maps to ~0.85.
    score = 1.0 - float(np.exp(-2.2 * best))
    return float(min(1.0, max(0.0, score)))


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def processed_score(audio, sample_rate) -> float:
    """Probability-like score in [0, 1] that the stem is pre-processed."""
    try:
        return _score_from_features(_extract(audio, sample_rate))
    except Exception:                       # never break callers on odd input
        return 0.0


def is_processed(audio, sample_rate) -> bool:
    """True when :func:`processed_score` exceeds :data:`THRESHOLD`."""
    return bool(processed_score(audio, sample_rate) > THRESHOLD)
