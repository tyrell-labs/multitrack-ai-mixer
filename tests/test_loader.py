"""test_loader.py — WAV/AIFF roundtrip, bad-file error, resample, FLAC/MP3 stub."""
import wave
import numpy as np
import pytest

from mixer.loader import LoaderError, UnsupportedFormatError, load_stem, resample


def _write_wav(path, sr, data_int16):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data_int16.astype(np.int16).tobytes())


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
    assert np.allclose(stem.audio, data, atol=3e-5)
    assert stem.provenance["source_path"] == str(p)
    assert stem.provenance["source_sample_rate"] == sr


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
    assert np.allclose(stem.audio, data, atol=3e-5)


def test_bad_file_error_names_file(tmp_path):
    p = tmp_path / "bad.wav"
    p.write_bytes(b"not a wav file at all" * 10)
    with pytest.raises(LoaderError) as ei:
        load_stem(p)
    assert "bad.wav" in str(ei.value)


def test_missing_file_error_names_file(tmp_path):
    p = tmp_path / "nope.wav"
    with pytest.raises((LoaderError, FileNotFoundError)) as ei:
        load_stem(p)
    assert "nope.wav" in str(ei.value)


def test_resample_helper():
    x = np.sin(2 * np.pi * 440 * np.arange(22050) / 22050).astype(np.float32)
    y = resample(x, 22050, 11025)
    assert len(y) == 11025
    t = np.arange(11025) / 11025
    assert np.allclose(y, np.sin(2 * np.pi * 440 * t), atol=0.02)
    assert resample(x, 22050, 22050).shape == x.shape


def test_flac_unsupported_without_soundfile(tmp_path):
    p = tmp_path / "x.flac"
    p.write_bytes(b"fLaC" + b"\x00" * 100)
    try:
        import soundfile  # noqa
        pytest.skip("soundfile is installed; FLAC path is available")
    except ImportError:
        pass
    with pytest.raises(UnsupportedFormatError) as ei:
        load_stem(p)
    assert "x.flac" in str(ei.value)
    assert "soundfile" in str(ei.value).lower()


def test_mp3_unsupported_without_soundfile(tmp_path):
    p = tmp_path / "x.mp3"
    p.write_bytes(b"ID3" + b"\x00" * 100)
    try:
        import soundfile  # noqa
        pytest.skip("soundfile is installed; MP3 path is available")
    except ImportError:
        pass
    with pytest.raises(UnsupportedFormatError) as ei:
        load_stem(p)
    assert "x.mp3" in str(ei.value)
