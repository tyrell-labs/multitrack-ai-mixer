"""Stem loading (R-014). Spec: docs/phase1-contract.md §2, §6."""
from __future__ import annotations

import os
import wave
from dataclasses import dataclass, field
from typing import Any, Dict, Union

import numpy as np


class MixerError(Exception):
    """Base class for every mixer error."""


class UnsupportedFormatError(MixerError):
    """Unknown extension, or FLAC/MP3 without the optional soundfile."""


class InvalidAudioFileError(MixerError):
    """File is missing, corrupt, or cannot be decoded."""


LoaderError = MixerError


DEFAULT_TARGET_SR = 22050
_FORMATS = {".wav": "wav", ".aif": "aiff", ".aiff": "aiff",
            ".flac": "flac", ".mp3": "mp3"}


@dataclass
class StemData:
    audio: np.ndarray
    sample_rate: int
    channels: int
    source_path: str
    provenance: Dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> float:
        return float(self.audio.shape[0] / self.sample_rate) if self.sample_rate else 0.0


def resample(audio: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr:
        return audio.copy()
    n_src = audio.shape[0]
    n_dst = max(1, int(round(n_src * dst_sr / src_sr)))
    if n_src == 1:
        return np.repeat(audio, n_dst, axis=0)
    x_src = np.arange(n_src, dtype=np.float64)
    x_dst = np.linspace(0.0, n_src - 1, n_dst, dtype=np.float64)
    out = np.empty((n_dst, audio.shape[1]), dtype=np.float32)
    for ch in range(audio.shape[1]):
        out[:, ch] = np.interp(x_dst, x_src, audio[:, ch].astype(np.float64)).astype(np.float32)
    return out


def _pcm_to_float(raw: bytes, width: int, n_frames: int, channels: int, path: str) -> np.ndarray:
    if width == 1:  # 8-bit PCM is unsigned
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        vals = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8)
                | (b[:, 2].astype(np.int32) << 16))
        vals = np.where(vals >= (1 << 23), vals - (1 << 24), vals).astype(np.float32)
        data = vals / 8388608.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise InvalidAudioFileError(f"Invalid audio file '{path}': unsupported sample width {width} bytes")
    expected = n_frames * channels
    data = data[:expected].reshape(n_frames, channels).astype(np.float32)
    # Guarantee contract invariant even for 1-sample files
    if data.shape[0] == 0:
        raise InvalidAudioFileError(f"Invalid audio file '{path}': no audio frames")
    return data


def _decode_wave(path_s: str, fmt: str) -> tuple:
    if fmt == "wav":
        try:
            with wave.open(path_s, "rb") as w:
                sr, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
                raw = w.readframes(n)
        except (wave.Error, EOFError, OSError) as e:
            raise InvalidAudioFileError(f"Invalid audio file '{path_s}': {e}") from e
    else:  # aiff
        try:
            import aifc  # stdlib, deprecated in 3.13 but present in 3.9-3.12
        except ImportError as e:
            raise UnsupportedFormatError(f"Unsupported format '{path_s}': aifc unavailable ({e})") from e
        try:
            with aifc.open(path_s, "rb") as w:
                sr, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
                raw = w.readframes(n)
        except (aifc.Error, EOFError, OSError) as e:
            raise InvalidAudioFileError(f"Invalid audio file '{path_s}': {e}") from e
    return _pcm_to_float(raw, width, n, ch, path_s), sr, ch, width


def load_stem(path: Union[str, os.PathLike], target_sr: int | None = 22050) -> StemData:
    """Load an audio file as float32 StemData. See contract §2."""
    path_s = os.fspath(path)
    if target_sr is not None and (not isinstance(target_sr, int) or target_sr <= 0):
        raise ValueError(f"target_sr must be a positive int or None, got {target_sr!r}")
    fmt = _FORMATS.get(os.path.splitext(path_s)[1].lower())
    if fmt is None:
        raise UnsupportedFormatError(f"Unsupported format '{path_s}': extension not in (.wav, .aif, .aiff, .flac, .mp3)")
    if not os.path.isfile(path_s):
        raise InvalidAudioFileError(f"Invalid audio file '{path_s}': file not found")

    if fmt in ("flac", "mp3"):
        try:
            import soundfile as sf  # optional dependency
        except ImportError as e:
            raise UnsupportedFormatError(
                f"Unsupported format '{path_s}': FLAC/MP3 decoding requires the optional "
                f"'soundfile' package, which is not installed") from e
        try:
            audio, sr = sf.read(path_s, always_2d=True, dtype="float32")
        except Exception as e:
            raise InvalidAudioFileError(f"Invalid audio file '{path_s}': {e}") from e
        audio = np.asarray(audio, dtype=np.float32)
        if audio.ndim == 1:
            audio = audio.reshape(-1, 1)
        if audio.shape[0] == 0:
            raise InvalidAudioFileError(f"Invalid audio file '{path_s}': no audio frames")
        ch, width = int(audio.shape[1]), 0
        decoder = "soundfile"
    else:
        audio, sr, ch, width = _decode_wave(path_s, fmt)
        decoder = "wave" if fmt == "wav" else "aifc"

    orig_sr = int(sr)
    out = audio
    resampled = False
    if target_sr is not None and target_sr != orig_sr:
        out = resample(audio, orig_sr, int(target_sr))
        resampled = True
        out_sr = int(target_sr)
    else:
        out_sr = orig_sr
    out = np.ascontiguousarray(out, dtype=np.float32)

    provenance = {
        "format": fmt,
        "decoder": decoder,
        "original_sample_rate": orig_sr,
        "original_channels": int(ch),
        "target_sample_rate": int(out_sr),
        "sample_width_bytes": int(width),
        "resampled": bool(resampled),
    }
    return StemData(audio=out, sample_rate=out_sr, channels=int(out.shape[1]),
                    source_path=path_s, provenance=provenance)
