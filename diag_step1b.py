"""Step 1b: compute frame-level dynamic range and crest factor for EQ, reverb stems."""
import numpy as np
import tempfile
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from mixer.loader import load_stem
from mixer.synth import generate_session

SR = 22050
DURATION = 5.0
SEEDS = [42, 7, 1, 2, 3]
_HOP = 2048


def apply_compression(audio):
    x = np.tanh(3.5 * np.asarray(audio, dtype=np.float64))
    m = np.max(np.abs(x))
    return x / m * 0.9 if m > 0 else x


def apply_eq(audio):
    from scipy.signal import butter, filtfilt
    b, a = butter(4, 100/(SR/2), btype='high')
    x = filtfilt(b, a, audio, axis=0)
    b, a = butter(2, 3000/(SR/2), btype='low', analog=False)
    x = filtfilt(b, a, x, axis=0)
    return x


def apply_reverb(audio):
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    ir = np.exp(-t * 5) * np.random.RandomState(123).randn(n)
    ir = ir / np.max(np.abs(ir)) * 0.3
    from scipy.signal import fftconvolve
    if audio.ndim == 2:
        out = np.zeros_like(audio)
        for c in range(audio.shape[1]):
            out[:, c] = fftconvolve(audio[:, c], ir, mode='full')[:audio.shape[0]]
        return out
    return fftconvolve(audio, ir, mode='full')[:audio.shape[0]]


def _frame_rms(mono: np.ndarray) -> np.ndarray:
    lvl = np.sqrt(np.convolve(mono * mono, np.ones(_HOP) / _HOP, mode="same")[::_HOP])
    return lvl[::2]


def _dynamic_range_db(rms: np.ndarray) -> float:
    if rms.size < 4:
        return 0.0
    p90 = np.percentile(rms, 90)
    p10 = np.percentile(rms, 10)
    if p10 <= 1e-20:
        return 100.0
    return 20.0 * np.log10(p90 / p10)


def _crest_factor(mono: np.ndarray, rms: np.ndarray) -> float:
    peak = np.max(np.abs(mono))
    mean_rms = np.mean(rms)
    if mean_rms <= 1e-20:
        return 100.0
    return peak / mean_rms


def _percentiles(values):
    if not values:
        return {}
    arr = np.array(values)
    return {
        'min': np.min(arr),
        'p5': np.percentile(arr, 5),
        'p25': np.percentile(arr, 25),
        'p50': np.percentile(arr, 50),
        'p75': np.percentile(arr, 75),
        'p95': np.percentile(arr, 95),
        'max': np.max(arr),
    }


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for kind in ["dry", "compression", "eq", "reverb"]:
            dr_vals = []
            cf_vals = []
            peaks = []
            for seed in SEEDS:
                meta = generate_session(seed, tmp, sr=SR, duration=DURATION)
                for stem in meta["stems"]:
                    audio = load_stem(os.path.join(tmp, stem["filename"]), target_sr=SR).audio
                    mono = audio.mean(axis=1) if audio.ndim == 2 else audio
                    
                    if kind == "dry":
                        pass
                    elif kind == "compression":
                        mono = apply_compression(audio).mean(axis=1)
                    elif kind == "eq":
                        mono = apply_eq(audio).mean(axis=1)
                    elif kind == "reverb":
                        mono = apply_reverb(audio).mean(axis=1)
                    
                    rms = _frame_rms(mono)
                    dr = _dynamic_range_db(rms)
                    cf = _crest_factor(mono, rms)
                    peak = np.max(np.abs(mono))
                    dr_vals.append(dr)
                    cf_vals.append(cf)
                    peaks.append(peak)
            
            print(f"\n=== {kind.upper()} ===")
            print(f"Peak: {_percentiles(peaks)}")
            print(f"Dynamic Range (90th-10th pctl, dB): {_percentiles(dr_vals)}")
            print(f"Crest Factor (peak/mean_rms): {_percentiles(cf_vals)}")


if __name__ == "__main__":
    main()