"""R-013 real-audio separation check (committed reproduction script).

Reproduces the REAL-audio numbers in docs/separation.md section 7 from the
project's own canonical loading path: ``mixer.loader.load_stem`` with
``target_sr=16000``. The numbers in ``docs/r013-real-results.json`` (this
script's output) are the only real-audio numbers that may be cited; the
earlier docs/separation.md section 7 numbers came from a lost /tmp script
(soundfile decode + FFT resample + peak normalisation) and are superseded.

How each track is loaded
------------------------
* Stay The Course (MP3, data/cache/...mp3): loaded directly via
  ``load_stem(path, target_sr=16000)``.
* Pathfinder (Vorbis OGG, data/cache/...oga): ``mixer.loader`` has NO .oga
  support (``_FORMATS`` covers wav/flac/mp3 only), so this script decodes the
  .oga exactly once with ``soundfile`` to a temporary WAV at the native
  sample rate (PCM_16), and then loads that WAV via the same canonical
  ``load_stem(..., target_sr=16000)`` path. The resampling to 16 kHz is
  therefore still done by ``mixer.loader`` (linear interpolation); only the
  container decode is done by soundfile. The temp WAV is deleted on exit.

Processing (small-first scale: 10 s excerpts only)
---------------------------------------------------
* Keep mono channel 0 of the post-resample audio (no mixdown averaging).
* NO peak/RMS normalisation of any kind.
* Slice samples 320000:480000 at 16 kHz (20-30 s), i.e. 160000 samples.
* mixture = stay_excerpt + pathfinder_excerpt (float64).
* ``separate_mixture(mixture, 16000, n_stems=2,
  references=[stay_excerpt, pathfinder_excerpt])`` from ``mixer.separate``.
* SI-SDR uses ``mixer.separate.si_sdr`` (the same definition
  tests/test_separate.py uses): alpha = <e, r>/<r, r>, then
  10*log10(||alpha r||^2 / ||e - alpha r||^2).
* Permutation-invariant: both assignments (identity and swapped) are
  computed; the better-mean assignment is reported as "best".
* Mixture baseline: SI-SDR of the raw mixture against each excerpt.
* Reconstruction: max|sum(estimates) - mixture|.

Usage (from the repo root, deterministic):
    python3 tools/r013_real_separation.py

Prints the results table and writes docs/r013-real-results.json.
Deps: numpy + soundfile only (plus the mixer package).
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from mixer.loader import load_stem
from mixer.separate import METHOD, separate_mixture, si_sdr

TARGET_SR = 16000
SLICE_START = 320000  # 20 s at 16 kHz
SLICE_END = 480000  # 30 s at 16 kHz (10 s excerpt)
N_STEMS = 2

ROOT = Path(__file__).resolve().parent.parent
STAY_PATH = ROOT / (
    "data/cache/kevin-macleod-stay-the-course-"
    "Kevin_MacLeod_-_Stay_The_Course_(cc-by)_(filmmusic).mp3"
)
PATH_PATH = ROOT / "data/cache/scott-buckley-pathfinder-Scott_Buckley_-_Pathfinder.oga"
OUT_PATH = ROOT / "docs/r013-real-results.json"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _excerpt(audio: np.ndarray) -> np.ndarray:
    """Mono channel 0, 20-30 s slice, no normalisation (float64)."""
    if audio.shape[0] < SLICE_END:
        raise ValueError(
            f"resampled audio too short: {audio.shape[0]} samples < {SLICE_END}"
        )
    return np.asarray(audio[SLICE_START:SLICE_END, 0], dtype=np.float64)


def _load_mp3(path: Path):
    """Kevin MP3: direct canonical load_stem path."""
    stem = load_stem(path, target_sr=TARGET_SR)
    return _excerpt(stem.audio), dict(stem.provenance)


def _load_oga_via_temp_wav(path: Path):
    """Pathfinder .oga: loader .oga gap -> soundfile decode to temp WAV at
    native rate (PCM_16), then canonical load_stem on that WAV."""
    data, native_sr = sf.read(str(path), always_2d=True, dtype="float64")
    with tempfile.TemporaryDirectory(prefix="r013-") as td:
        tmp_wav = Path(td) / "pathfinder-native.wav"
        sf.write(str(tmp_wav), data, int(native_sr), subtype="PCM_16")
        stem = load_stem(tmp_wav, target_sr=TARGET_SR)
        provenance = dict(stem.provenance)
    provenance["oga_conversion"] = (
        "decoded once with soundfile to a temporary WAV at native rate "
        f"{int(native_sr)} Hz (PCM_16), then load_stem(target_sr=16000); "
        "mixer.loader has no .oga support"
    )
    return _excerpt(stem.audio), provenance


def _r4(x: float) -> float:
    return round(float(x), 4)


def main() -> int:
    for p in (STAY_PATH, PATH_PATH):
        if not p.exists():
            raise FileNotFoundError(f"missing cached audio: {p}")

    stay, stay_prov = _load_mp3(STAY_PATH)
    pathfinder, path_prov = _load_oga_via_temp_wav(PATH_PATH)

    mixture = stay + pathfinder
    result = separate_mixture(
        mixture,
        TARGET_SR,
        n_stems=N_STEMS,
        references=[stay, pathfinder],
    )
    estimates = np.asarray(result["estimates"], dtype=np.float64)
    if estimates.shape != (N_STEMS, mixture.size):
        raise ValueError(f"unexpected estimates shape {estimates.shape}")

    identity = [si_sdr(estimates[0], stay), si_sdr(estimates[1], pathfinder)]
    swapped = [si_sdr(estimates[1], stay), si_sdr(estimates[0], pathfinder)]
    if float(np.mean(identity)) >= float(np.mean(swapped)):
        best_assignment = "identity"
        best = identity
    else:
        best_assignment = "swapped"
        best = swapped
    baseline = [si_sdr(mixture, stay), si_sdr(mixture, pathfinder)]
    recon_max = float(np.max(np.abs(np.sum(estimates, axis=0) - mixture)))

    def _mean(v):
        return _r4(np.mean(v))

    payload = {
        "script": "tools/r013_real_separation.py",
        "command": "python3 tools/r013_real_separation.py",
        "method": METHOD,
        "sample_rate": TARGET_SR,
        "slice": {
            "start_sample": SLICE_START,
            "end_sample": SLICE_END,
            "start_s": SLICE_START / TARGET_SR,
            "end_s": SLICE_END / TARGET_SR,
            "n_samples": SLICE_END - SLICE_START,
        },
        "n_stems": N_STEMS,
        "normalisation": "none (no peak/RMS normalisation)",
        "mono": "channel 0 only",
        "si_sdr_definition": (
            "mixer.separate.si_sdr (same as tests/test_separate.py): "
            "alpha=<e,r>/<r,r>; 10*log10(||alpha r||^2/||e-alpha r||^2)"
        ),
        "loader_provenance": {
            "stay_the_course": {
                "source_file": str(STAY_PATH.relative_to(ROOT)),
                "sha256": _sha256(STAY_PATH),
                "via": "mixer.loader.load_stem(path, target_sr=16000) directly (MP3)",
                "provenance": stay_prov,
            },
            "pathfinder": {
                "source_file": str(PATH_PATH.relative_to(ROOT)),
                "sha256": _sha256(PATH_PATH),
                "via": (
                    "mixer.loader has no .oga support: decoded once with "
                    "soundfile to a temporary WAV at native rate (PCM_16), "
                    "then mixer.loader.load_stem(tmp_wav, target_sr=16000)"
                ),
                "provenance": path_prov,
            },
        },
        "separated_si_sdr_db": {
            "stay_the_course": _r4(best[0]),
            "pathfinder": _r4(best[1]),
            "mean": _mean(best),
        },
        "best_assignment": best_assignment,
        "swapped_assignment_si_sdr_db": {
            "stay_the_course": _r4(swapped[0]),
            "pathfinder": _r4(swapped[1]),
            "mean": _mean(swapped),
        },
        "mixture_baseline_si_sdr_db": {
            "stay_the_course": _r4(baseline[0]),
            "pathfinder": _r4(baseline[1]),
            "mean": _mean(baseline),
        },
        "delta_separated_minus_baseline_db": {
            "stay_the_course": _r4(best[0] - baseline[0]),
            "pathfinder": _r4(best[1] - baseline[1]),
            "mean": _r4(np.mean(best) - np.mean(baseline)),
        },
        "reconstruction_max_abs": recon_max,
        "tagged_si_sdr_db_from_separate_mixture": result.get("si_sdr_db"),
        "notes": (
            "Means are computed from unrounded values, then rounded to 4 dp. "
            "Small-first scale: 10 s excerpts, 16 kHz mono, 2 tracks, n_stems=2."
        ),
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")

    print("R-013 real-audio separation (loader-based, 20-30 s slice @ 16 kHz)")
    print(f"method={METHOD}  best_assignment={best_assignment}")
    print(
        f"{'metric':<38}{'Stay':>10}{'Pathfinder':>12}{'mean':>10}"
    )
    rows = [
        ("separated SI-SDR (best)", best),
        ("swapped assignment", swapped),
        ("mixture baseline SI-SDR", baseline),
        ("delta (separated - baseline)", [b - s for b, s in zip(best, baseline)]),
    ]
    for label, vals in rows:
        print(f"{label:<38}{_r4(vals[0]):>+10.4f}{_r4(vals[1]):>+12.4f}{_mean(vals):>+10.4f}")
    print(f"reconstruction max|sum(estimates)-mixture| = {recon_max:.3e}")
    print(f"wrote {OUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
