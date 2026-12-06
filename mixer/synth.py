"""Deterministic synthetic session generator (R-012). Spec: contract §3, §6."""
from __future__ import annotations

import json
import random
import wave
from pathlib import Path
from typing import List, Optional, Union

import numpy as np

INSTRUMENTS: List[str] = ["drums", "bass", "keys", "pad", "guitar-lead", "bvox"]
TEMPOS = [90.0, 100.0, 110.0, 120.0]
KEYS = ["C", "G", "D", "A", "F"]
# Semitone offsets from C for each key; root freqs keep every note in a safe range.
_KEY_ROOT = {"C": 261.63, "G": 196.00, "D": 293.66, "A": 220.00, "F": 174.61}
_SCALE = [0, 2, 4, 5, 7, 9, 11]  # major scale


def _note_freq(root: float, semitones: int) -> float:
    return root * (2.0 ** (semitones / 12.0))


def _write_wav(path: Path, audio: np.ndarray, sr: int) -> float:
    pcm = np.clip(audio * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(int(audio.shape[1]))
        w.setsampwidth(2)
        w.setframerate(int(sr))
        w.writeframes(pcm.tobytes())
    return float(np.max(np.abs(pcm.astype(np.float32) / 32768.0))) if pcm.size else 0.0


def _normalise(audio: np.ndarray, peak_target: float = 0.8) -> np.ndarray:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak <= 0.0:
        return audio.astype(np.float32)
    return (audio * (peak_target / peak)).astype(np.float32)


def _arpeggio(rng: random.Random, rng_np: np.random.Generator, sr: int, n: int,
              root: float, tempo: float, base_octave: int, wave_kind: str,
              decay: float, level: float) -> np.ndarray:
    """Plucked/arpeggiated notes on the beat grid; one seeded pitch walk."""
    out = np.zeros(n, dtype=np.float32)
    beat_len = max(1, int(round(60.0 / tempo * sr / 2.0)))  # eighth notes
    t = np.arange(n, dtype=np.float64) / sr
    idx = 0
    while idx * beat_len < n:
        start = idx * beat_len
        semi = _SCALE[rng.randrange(len(_SCALE))] + 12 * rng.choice([0, 1])
        freq = _note_freq(root, semi + base_octave)
        length = int(beat_len * rng.uniform(0.5, 1.0))
        end = min(n, start + length)
        tt = t[start:end] - t[start]
        env = np.exp(-tt * decay)
        if wave_kind == "saw":
            sig = 2.0 * (freq * tt % 1.0) - 1.0
        elif wave_kind == "square":
            sig = np.sign(np.sin(2 * np.pi * freq * tt)) * 0.6
        else:  # sine + soft harmonic
            sig = np.sin(2 * np.pi * freq * tt) + 0.3 * np.sin(2 * np.pi * 2 * freq * tt)
        out[start:end] += (sig * env * level).astype(np.float32)
        idx += 1
    return out


def _drums(rng: random.Random, rng_np: np.random.Generator, sr: int, n: int, tempo: float) -> np.ndarray:
    out = np.zeros(n, dtype=np.float32)
    beat = int(round(60.0 / tempo * sr))
    t = np.arange(n, dtype=np.float64) / sr
    for b in range((n + beat - 1) // beat):
        start = b * beat
        # kick on every beat
        L = min(int(0.25 * sr), n - start)
        tt = t[:L]
        kick = np.sin(2 * np.pi * (120.0 * np.exp(-tt * 20.0) + 40.0) * tt) * np.exp(-tt * 18.0)
        out[start:start + L] += (kick * 0.9).astype(np.float32)
        # hat on off-beats: short seeded noise burst
        hstart = start + beat // 2
        if hstart < n:
            HL = min(int(0.05 * sr), n - hstart)
            noise = rng_np.standard_normal(HL).astype(np.float32)
            out[hstart:hstart + HL] += (noise * np.exp(-np.arange(HL) / (0.01 * sr)) * 0.25).astype(np.float32)
        # snare on beats 2 & 4 of each bar (seeded bar length of 4 beats)
        if b % 4 in (1, 3):
            SL = min(int(0.18 * sr), n - start)
            noise = rng_np.standard_normal(SL).astype(np.float32)
            tone = np.sin(2 * np.pi * 190.0 * t[:SL]) * np.exp(-t[:SL] * 30.0)
            out[start:start + SL] += ((noise * 0.3 + tone * 0.3) * np.exp(-t[:SL] * 12.0)).astype(np.float32)
    return out


def _bass(rng: random.Random, rng_np: np.random.Generator, sr: int, n: int, root: float, tempo: float) -> np.ndarray:
    out = np.zeros(n, dtype=np.float32)
    beat_len = int(round(60.0 / tempo * sr))
    t = np.arange(n, dtype=np.float64) / sr
    for b in range((n + beat_len - 1) // beat_len):
        start = b * beat_len
        semi = _SCALE[rng.randrange(4)]  # low scale degrees
        freq = _note_freq(root / 2.0, semi)
        L = int(beat_len * 0.95)
        end = min(n, start + L)
        tt = t[start:end] - t[start]
        env = np.minimum(1.0, tt * 200.0) * np.exp(-tt * 3.0)
        sig = np.sin(2 * np.pi * freq * tt) + 0.4 * np.sin(2 * np.pi * 2 * freq * tt) + 0.15 * np.sin(2 * np.pi * 3 * freq * tt)
        out[start:end] += (sig * env * 0.7).astype(np.float32)
    return out


def _pad(rng: random.Random, rng_np: np.random.Generator, sr: int, n: int, root: float, tempo: float) -> np.ndarray:
    out = np.zeros((n, 2), dtype=np.float32)
    bar = int(round(60.0 / tempo * sr * 4))
    t = np.arange(n, dtype=np.float64) / sr
    angle = 0.0
    for b in range((n + bar - 1) // bar):
        start = b * bar
        end = min(n, start + bar)
        tt = t[start:end] - t[start]
        env = np.minimum(1.0, tt * 2.0) * np.minimum(1.0, (t[end - 1] - t[start:end]) * 2.0 + 0.2)
        chord = [0, 4, 7, 11]
        semis = [chord[rng.randrange(len(chord))] for _ in chord]
        for ch in range(2):
            sig = np.zeros(end - start, dtype=np.float64)
            for s in semis:
                f = _note_freq(root, s + 12)
                sig += np.sin(2 * np.pi * f * t[start:end] + angle) + 0.25 * np.sin(2 * np.pi * 2 * f * t[start:end])
            sig *= env * 0.18
            out[start:end, ch] = sig.astype(np.float32)
        angle += 0.7  # slow stereo detune drift
    return out


def _bvox(rng: random.Random, rng_np: np.random.Generator, sr: int, n: int, root: float, tempo: float) -> np.ndarray:
    """Vocal-like: sine + vibrato + formant-ish harmonics, legato phrases."""
    out = np.zeros(n, dtype=np.float32)
    beat_len = int(round(60.0 / tempo * sr))
    t = np.arange(n, dtype=np.float64) / sr
    for b in range((n + beat_len - 1) // beat_len):
        if rng.random() < 0.25:  # rests between phrases
            continue
        start = b * beat_len
        semi = _SCALE[rng.randrange(len(_SCALE))] + 12
        freq = _note_freq(root, semi)
        L = int(beat_len * rng.uniform(0.8, 1.0))
        end = min(n, start + L)
        tt = t[start:end] - t[start]
        vibrato = 1.0 + 0.006 * np.sin(2 * np.pi * 5.5 * tt)
        phase = 2 * np.pi * freq * np.cumsum(vibrato) / sr
        env = np.minimum(1.0, tt * 25.0) * np.exp(-tt * 1.5)
        sig = (np.sin(phase) + 0.5 * np.sin(2 * phase) + 0.25 * np.sin(3 * phase)
               + 0.1 * np.sin(4 * phase)) * env * 0.55
        out[start:end] += sig.astype(np.float32)
    return out


_RENDER = {
    "drums": lambda rng, rnp, sr, n, root, tempo: _drums(rng, rnp, sr, n, tempo),
    "bass": lambda rng, rnp, sr, n, root, tempo: _bass(rng, rnp, sr, n, root, tempo),
    "keys": lambda rng, rnp, sr, n, root, tempo: _arpeggio(rng, rnp, sr, n, root, tempo, 0, "sine", 6.0, 0.6),
    "pad": lambda rng, rnp, sr, n, root, tempo: _pad(rng, rnp, sr, n, root, tempo),
    "guitar-lead": lambda rng, rnp, sr, n, root, tempo: _arpeggio(rng, rnp, sr, n, root, tempo, 12, "saw", 9.0, 0.45),
    "bvox": lambda rng, rnp, sr, n, root, tempo: _bvox(rng, rnp, sr, n, root, tempo),
}


def generate_session(seed: int, out_dir: Union[str, Path], sr: int = 22050,
                     duration: float = 8.0, instruments: Optional[List[str]] = None) -> dict:
    """Generate a deterministic labelled session. See contract §3."""
    if not isinstance(seed, int):
        raise ValueError(f"seed must be an int, got {seed!r}")
    if not isinstance(sr, int) or sr <= 0:
        raise ValueError(f"sr must be a positive int, got {sr!r}")
    if not duration or duration <= 0:
        raise ValueError(f"duration must be positive, got {duration!r}")
    names = list(INSTRUMENTS) if instruments is None else list(instruments)
    for name in names:
        if name not in INSTRUMENTS:
            raise ValueError(f"unknown instrument {name!r}; known instruments: {INSTRUMENTS}")
    if not names:
        raise ValueError("instruments must not be empty")

    rng = random.Random(seed)
    # Seeded numpy generator forked from the same stream (deterministic, independent of global state)
    rng_np = np.random.default_rng(seed * 1000003 + 17)
    tempo = TEMPOS[rng.randrange(len(TEMPOS))]
    key = KEYS[rng.randrange(len(KEYS))]
    root = _KEY_ROOT[key]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    n = int(round(sr * duration))

    stems = []
    for name in names:
        audio = _RENDER[name](rng, rng_np, sr, n, root, tempo)
        if audio.ndim == 1:
            audio = audio.reshape(-1, 1)
        audio = _normalise(audio)
        filename = f"{name}.wav"
        peak = _write_wav(out / filename, audio, sr)
        stems.append({
            "instrument": name,
            "filename": filename,
            "path": filename,
            "channels": int(audio.shape[1]),
            "sample_rate": int(sr),
            "duration": float(audio.shape[0] / sr),
            "peak": float(round(peak, 6)),
        })

    manifest = {
        "seed": int(seed),
        "sample_rate": int(sr),
        "duration": float(duration),
        "tempo_bpm": float(tempo),
        "key": key,
        "instruments": list(names),
        "stems": stems,
        "version": 1,
    }
    labels = {
        "seed": int(seed),
        "tempo_bpm": float(tempo),
        "key": key,
        "sample_rate": int(sr),
        "duration": float(duration),
        "labels": [{"instrument": s["instrument"], "filename": s["filename"], "path": s["path"]} for s in stems],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    (out / "labels.json").write_text(json.dumps(labels, sort_keys=True, indent=2) + "\n")
    return manifest
