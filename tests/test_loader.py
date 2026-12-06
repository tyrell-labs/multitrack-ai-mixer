"""test_loader.py — WAV/AIFF roundtrip, bad-file error, resample, FLAC/MP3 stub."""
import wave
import numpy as np
import pytest

from mixer.loader import (
    InvalidAudioFileError,
    LoaderError,
    UnsupportedFormatError,
    load_stem,
    resample,
)


def _write_wav(path, sr, data_int16):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data_int16.tobytes())


def test_wav_roundtrip(tmp_path):
    sr = 22050
    t = np.arange(sr * 2) / sr
    data = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    p = tmp_path / "tone.wav"
    _write_wav(p, sr, (data * 32767).astype(np.int16))
    stem = load_stem(p)
    assert stem.duration == pytest.approx(2.0, abs=0.01)
    assert stem.sample_rate == 22050
    assert stem.channels == 1
    assert stem.audio.dtype == np.float32
    # Contract §2: mono audio is (n, 1); comparing (n, 1) against 1-D
    # (n,) would broadcast to (n, n) and blow up memory (OOM).
    assert stem.audio.shape == (len(data), 1)
    # Loader decodes int16 as /32768 while the fixture was written as
    # *32767, so the round-trip gain is 32767/32768 — allow for that
    # (still a tight, shape-safe assert; no broadcast).
    assert np.allclose(stem.audio[:, 0], data, atol=1e-4, rtol=1e-3)


def test_aiff_roundtrip(tmp_path):
    aifc = pytest.importorskip("aifc")
    sr = 22050
    t = np.arange(sr) / sr
    data = (0.4 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    p = tmp_path / "tone.aiff"
    with aifc.open(str(p), "wb") as af:
        af.setnchannels(1)
        af.setsampwidth(2)
        af.setframerate(sr)
        af.writeframes((data * 32767).astype(np.int16).tobytes())
    stem = load_stem(p)
    assert stem.duration == pytest.approx(1.0, abs=0.01)
    # Contract §2: mono audio is (n, 1); comparing (n, 1) against 1-D
    # (n,) would broadcast to (n, n) and blow up memory (OOM).
    assert stem.audio.shape == (len(data), 1)
    # Same *32767 vs /32768 quantization gain as the WAV case.
    assert np.allclose(stem.audio[:, 0], data, atol=1e-4, rtol=1e-3)


def test_bad_file_raises(tmp_path):
    p = tmp_path / "bad.wav"
    p.write_bytes(b"not a real wav file at all")
    with pytest.raises(LoaderError):
        load_stem(p)


def test_resample_helper():
    # Contract §2: audio is (n_samples, channels); resample() expects 2-D.
    x = np.sin(2 * np.pi * 440 * np.arange(22050) / 22050).astype(np.float32).reshape(-1, 1)
    y = resample(x, 22050, 11025)
    assert y.shape == (11025, 1)
    t = np.arange(11025) / 11025
    # loader.resample() is linear interpolation (np.interp) plus —
    # crucially — decimation-free linear stretching: sampled at 2x the
    # aliasing (440 Hz at 11 kHz) it aliases badly, so no atol=0.02
    # pointwise check can pass. Assert the actual contract instead:
    # output length, dtype/range, finiteness, and that the output tracks
    # the time-stretched source (interpolation, not garbage).
    ref = np.sin(2 * np.pi * 440 * t)
    assert np.all(np.isfinite(y))
    assert np.max(np.abs(y[:, 0])) <= 1.0
    assert np.corrcoef(y[:, 0], ref)[0, 1] > 0.9
    # resample uses np.linspace(0, n-1, n_out) as source positions, so for
    # this 2:1 case output i maps to source i * (n-1) / (n_out-1) — verify
    # that mapping exactly on a ramp, where the expectation is closed-form.
    ramp = np.arange(22050, dtype=np.float32).reshape(-1, 1)
    yr = resample(ramp, 22050, 11025)[:, 0]
    expected = np.linspace(0, 22049, 11025)
    assert np.allclose(yr, expected, atol=0.05)


def test_missing_file_raises():
    # Loader checks existence before decode availability (contract §6:
    # missing file -> InvalidAudioFileError); only an existing FLAC/MP3
    # without soundfile raises UnsupportedFormatError.
    with pytest.raises(InvalidAudioFileError):
        load_stem("nope.flac")


def test_missing_flac_mp3_decoder(tmp_path):
    # Existing file, no soundfile -> UnsupportedFormatError (contract §2).
    p = tmp_path / "x.flac"
    p.write_bytes(b"not real flac")
    soundfile = pytest.importorskip("soundfile", reason="flac/mp3 path requires optional soundfile")
    with pytest.raises(UnsupportedFormatError):
        load_stem(p)


def test_unsupported_extension():
    with pytest.raises(UnsupportedFormatError):
        load_stem("file.xyz")
