#!/usr/bin/env python3
"""Measure integrated loudness (ITU-R BS.1770-4 / EBU R128, gated) and
true peak (4x oversampled, dBTP) of a WAV file.
Usage: python3 measure.py file.wav [--json]
Stdlib + numpy + scipy-free (FIR oversampling via numpy.convolve)."""
import json, sys, wave
import numpy as np


def read_wav(path):
    with wave.open(path, 'rb') as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw == 2:
        x = np.frombuffer(raw, '<i2').astype(np.float64) / 32768.0
    elif sw == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v & 0x800000, v - 0x1000000, v)
        x = v.astype(np.float64) / 8388608.0
    elif sw == 4:
        x = np.frombuffer(raw, '<i4').astype(np.float64) / 2147483648.0
    else:
        raise SystemExit('unsupported sample width %d' % sw)
    return sr, x.reshape(-1, ch).T  # (channels, samples)


def biquad(x, b, a):
    # direct form I, vectorised over channels by loop over samples (slow but exact)
    y = np.zeros_like(x)
    b0, b1, b2 = b
    a1, a2 = a
    for c in range(x.shape[0]):
        x1 = x2 = y1 = y2 = 0.0
        xs = x[c]
        out = np.empty(xs.shape[0])
        for i, xi in enumerate(xs):
            yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            out[i] = yi
            x2, x1, y2, y1 = x1, xi, y1, yi
        y[c] = out
    return y


def k_weight(x, sr):
    # BS.1770 pre-filter (high shelf) and RLB high-pass, coefficients computed for sr
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = np.tan(np.pi * f0 / sr)
    Vh = 10 ** (G / 20.0)
    Vb = Vh ** 0.4996667741545416
    a0 = 1.0 + K / Q + K * K
    b = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a = [2 * (K * K - 1.0) / a0, (1.0 - K / Q + K * K) / a0]
    x = biquad(x, b, a)
    f0, Q = 38.13547087602444, 0.5003270373238773
    K = np.tan(np.pi * f0 / sr)
    a0 = 1.0 + K / Q + K * K
    b = [1.0 / a0, -2.0 / a0, 1.0 / a0]
    a = [2 * (K * K - 1.0) / a0, (1.0 - K / Q + K * K) / a0]
    return biquad(x, b, a)


def integrated_lufs(sr, x):
    y = k_weight(x, sr)
    ms = np.mean(y * y, axis=1)  # per channel, unity weights for stereo L/R
    z = ms.sum()
    block = int(round(0.4 * sr))
    step = int(round(0.1 * sr))
    n = y.shape[1]
    starts = np.arange(0, n - block + 1, step)
    if len(starts) == 0:
        raise SystemExit('file shorter than 400 ms')
    csum = np.concatenate([np.zeros((y.shape[0], 1)), np.cumsum(y * y, axis=1)], axis=1)
    bms = (csum[:, starts + block] - csum[:, starts]) / block
    loud = -0.691 + 10 * np.log10(np.sum(bms, axis=0) + 1e-300)
    gated = loud[loud > -70.0]
    p1 = 10 * np.log10(np.mean(np.sum(bms, axis=0)[loud > -70.0]) + 1e-300) if gated.size else -np.inf
    rel = p1 - 10.0
    final = gated[gated > rel]
    if final.size == 0:
        return float('-inf')
    # power-mean of blocks above relative gate
    pw = np.sum(bms, axis=0)[loud > rel]
    return float(-0.691 + 10 * np.log10(np.mean(pw)))


def true_peak_dbtp(x, factor=4, taps=48):
    # windowed-sinc oversampling filter (Kaiser window, beta 8)
    n = np.arange(-taps, taps + 1)
    h = np.sinc(n / factor) * np.kaiser(len(n), 8.0)
    h = h / np.sum(h) * factor
    peak = 0.0
    for c in range(x.shape[0]):
        up = np.zeros(x.shape[1] * factor)
        up[::factor] = x[c]
        y = np.convolve(up, h, mode='same')
        peak = max(peak, float(np.max(np.abs(y))))
    return 20 * np.log10(peak + 1e-300), 20 * np.log10(np.max(np.abs(x)) + 1e-300)


def main():
    path = sys.argv[1]
    sr, x = read_wav(path)
    lufs = integrated_lufs(sr, x)
    tp, sample_peak = true_peak_dbtp(x)
    res = {'file': path, 'sample_rate': sr, 'channels': x.shape[0],
           'duration_s': round(x.shape[1] / sr, 3),
           'integrated_lufs': round(lufs, 2), 'true_peak_dbtp': round(tp, 2),
           'sample_peak_dbfs': round(sample_peak, 2),
           'target_lufs': -14.0, 'lufs_ok': bool(abs(lufs + 14.0) <= 1.0),
           'target_dbtp_max': -1.0, 'dbtp_ok': bool(tp <= -1.0)}
    print(json.dumps(res, indent=2))


if __name__ == '__main__':
    main()
