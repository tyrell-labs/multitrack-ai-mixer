"""Track-level edits with an undo stack (R-023).

Each track holds an ordered list of edits.  Every edit is an immutable dict
that validates against ``schemas/mix-edit.schema.json``.  An undo stack lets
the user step back edit-by-edit; ``undo_all`` restores the exact baseline
render so it is bit-identical (0.0 dB tolerance) to a fresh render of the
un-edited mix.

Only stdlib + numpy.  Offline and deterministic.
"""

from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from mixer.engine import MixerError


class EditError(MixerError):
    """Raised for invalid or unsupported edits."""


# ---------------------------------------------------------------------------
# Edit operations (each maps to a single edit dict validated by the schema)
# ---------------------------------------------------------------------------

VALID_OPERATIONS = ("trim", "gain", "pan", "mute", "solo", "cut", "fade")


def _new_edit(op: str, track_id: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build a canonical edit dict."""
    return {
        "version": 1,
        "op": op,
        "track_id": track_id,
        "params": params or {},
    }


def trim_edit(track_id: str, start_s: float, end_s: float) -> Dict[str, Any]:
    """Trim track to [start_s, end_s)."""
    return _new_edit("trim", track_id, {"start_s": start_s, "end_s": end_s})


def gain_edit(track_id: str, gain_db: float) -> Dict[str, Any]:
    """Apply a per-track gain in dB."""
    return _new_edit("gain", track_id, {"gain_db": gain_db})


def pan_edit(track_id: str, pan: float) -> Dict[str, Any]:
    """Pan track (-1 left .. +1 right)."""
    return _new_edit("pan", track_id, {"pan": pan})


def mute_edit(track_id: str, muted: bool = True) -> Dict[str, Any]:
    """Mute/unmute a track."""
    return _new_edit("mute", track_id, {"muted": muted})


def solo_edit(track_id: str, soloed: bool = True) -> Dict[str, Any]:
    """Solo/unsolo a track."""
    return _new_edit("solo", track_id, {"soloed": soloed})


def cut_edit(track_id: str, start_s: float, end_s: float) -> Dict[str, Any]:
    """Cut (remove) [start_s, end_s) from a track."""
    return _new_edit("cut", track_id, {"start_s": start_s, "end_s": end_s})


def fade_edit(track_id: str, kind: str, start_s: float, end_s: float,
              gain_start_db: float = -60.0, gain_end_db: float = 0.0) -> Dict[str, Any]:
    """Apply a fade-in or fade-out."""
    return _new_edit("fade", track_id, {
        "kind": kind, "start_s": start_s, "end_s": end_s,
        "gain_start_db": gain_start_db, "gain_end_db": gain_end_db,
    })


# ---------------------------------------------------------------------------
# Edit application to audio (float64, (N, C))
# ---------------------------------------------------------------------------

def _apply_trim(audio: np.ndarray, sr: int, start_s: float, end_s: float) -> np.ndarray:
    n = audio.shape[0]
    start = int(round(start_s * sr))
    end = int(round(end_s * sr))
    start = max(0, min(start, n))
    end = max(start, min(end, n))
    return audio[start:end].copy()


def _apply_gain(audio: np.ndarray, gain_db: float) -> np.ndarray:
    factor = 10.0 ** (gain_db / 20.0)
    return audio * factor


def _apply_pan(audio: np.ndarray, pan: float) -> np.ndarray:
    """Constant-power pan.  pan=-1 -> full left, pan=1 -> full right."""
    if audio.shape[1] < 2:
        return audio.copy()
    pan = max(-1.0, min(1.0, pan))
    # Equal-power law
    left = math.cos((pan + 1.0) * math.pi / 4.0)
    right = math.sin((pan + 1.0) * math.pi / 4.0)
    out = audio.copy()
    out[:, 0] *= left
    out[:, 1] *= right
    return out


def _apply_mute(audio: np.ndarray, muted: bool) -> np.ndarray:
    if muted:
        return np.zeros_like(audio)
    return audio.copy()


def _apply_cut(audio: np.ndarray, sr: int, start_s: float, end_s: float) -> np.ndarray:
    n = audio.shape[0]
    start = int(round(start_s * sr))
    end = int(round(end_s * sr))
    start = max(0, min(start, n))
    end = max(start, min(end, n))
    return np.concatenate([audio[:start], audio[end:]], axis=0)


def _apply_fade(audio: np.ndarray, sr: int, kind: str, start_s: float, end_s: float,
                gain_start_db: float, gain_end_db: float) -> np.ndarray:
    n = audio.shape[0]
    start = int(round(start_s * sr))
    end = int(round(end_s * sr))
    start = max(0, min(start, n))
    end = max(start, min(end, n))
    if end <= start:
        return audio.copy()
    out = audio.copy()
    ramp_len = end - start
    t = np.linspace(0.0, 1.0, ramp_len)
    if kind == "in":
        env = t  # 0 -> 1
    elif kind == "out":
        env = 1.0 - t  # 1 -> 0
    else:
        raise EditError(f"Unknown fade kind '{kind}'")
    # Convert dB gains to linear amplitude factors
    g_start = 10.0 ** (gain_start_db / 20.0)
    g_end = 10.0 ** (gain_end_db / 20.0)
    gain_env = g_start + (g_end - g_start) * env
    out[start:end] = out[start:end] * gain_env[:, None]
    return out


EDIT_APPLY = {
    "trim": lambda a, sr, p: _apply_trim(a, sr, p["start_s"], p["end_s"]),
    "gain": lambda a, sr, p: _apply_gain(a, p["gain_db"]),
    "pan": lambda a, sr, p: _apply_pan(a, p["pan"]),
    "mute": lambda a, sr, p: _apply_mute(a, p["muted"]),
    "solo": lambda a, sr, p: _apply_mute(a, p["soloed"]),  # solo handled at track level
    "cut": lambda a, sr, p: _apply_cut(a, sr, p["start_s"], p["end_s"]),
    "fade": lambda a, sr, p: _apply_fade(a, sr, p["kind"], p["start_s"], p["end_s"],
                                         p["gain_start_db"], p["gain_end_db"]),
}


# ---------------------------------------------------------------------------
# Schema validation (lightweight, no jsonschema dependency)
# ---------------------------------------------------------------------------

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "mix-edit.schema.json"

_SCHEMA_CACHE: Optional[Dict[str, Any]] = None


def _load_schema() -> Dict[str, Any]:
    global _SCHEMA_CACHE
    if _SCHEMA_CACHE is None:
        with open(SCHEMA_PATH, "r") as f:
            _SCHEMA_CACHE = json.load(f)
    return _SCHEMA_CACHE


def validate_edit(edit: Dict[str, Any]) -> None:
    """Validate an edit dict against the JSON schema (stdlib-only subset).

    Raises EditError if the edit is invalid.
    """
    schema = _load_schema()

    def _check_type(value: Any, expected: str) -> None:
        if expected == "object":
            if not isinstance(value, dict):
                raise EditError(f"Expected object, got {type(value).__name__}")
        elif expected == "array":
            if not isinstance(value, list):
                raise EditError(f"Expected array, got {type(value).__name__}")
        elif expected == "string":
            if not isinstance(value, str):
                raise EditError(f"Expected string, got {type(value).__name__}")
        elif expected == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                raise EditError(f"Expected integer, got {type(value).__name__}")
        elif expected == "number":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise EditError(f"Expected number, got {type(value).__name__}")
        elif expected == "boolean":
            if not isinstance(value, bool):
                raise EditError(f"Expected boolean, got {type(value).__name__}")
        elif expected == "null":
            if value is not None:
                raise EditError(f"Expected null, got {type(value).__name__}")

    def _validate_node(node: Dict[str, Any], data: Any, path: str = "root") -> None:
        node_type = node.get("type")
        if node_type:
            _check_type(data, node_type)
        if not isinstance(data, dict):
            return
        # -- required properties --
        required = node.get("required", [])
        for key in required:
            if key not in data:
                raise EditError(f"{path}: missing required property '{key}'")
        # -- properties --
        properties = node.get("properties", {})
        for key, sub_schema in properties.items():
            if key in data:
                _validate_node(sub_schema, data[key], f"{path}.{key}")
        # -- enum --
        enum = node.get("enum")
        if enum is not None and data not in enum:
            raise EditError(f"{path}: value {data!r} not in {enum}")
        # -- const --
        const = node.get("const")
        if const is not None and data != const:
            raise EditError(f"{path}: value {data!r} != {const!r}")
        # -- additionalProperties: false --
        if node.get("additionalProperties") is False:
            for key in data:
                if key not in properties:
                    raise EditError(f"{path}: unexpected property '{key}'")

    root = schema
    if root.get("type") == "object":
        _check_type(edit, "object")
    _validate_node(root, edit)


# ---------------------------------------------------------------------------
# TrackEditState — per-track edit stack
# ---------------------------------------------------------------------------

@dataclass
class TrackEditState:
    """Holds the current (edited) audio and the undo stack for one track."""

    track_id: str
    baseline_audio: np.ndarray  # pristine render for this track
    sample_rate: int
    edits: List[Dict[str, Any]] = field(default_factory=list)
    # Undo stack: list of snapshots (audio after each edit)
    _undo_stack: List[np.ndarray] = field(default_factory=list, repr=False)

    @property
    def current_audio(self) -> np.ndarray:
        return self._undo_stack[-1] if self._undo_stack else self.baseline_audio.copy()

    def apply_edit(self, edit: Dict[str, Any]) -> None:
        """Validate, append, and apply an edit to this track."""
        validate_edit(edit)
        op = edit["op"]
        if op not in VALID_OPERATIONS:
            raise EditError(f"Unknown edit op '{op}'")
        params = edit.get("params", {})
        audio = self.current_audio
        new_audio = EDIT_APPLY[op](audio, self.sample_rate, params)
        self.edits.append(copy.deepcopy(edit))
        self._undo_stack.append(new_audio)

    def undo(self) -> Optional[Dict[str, Any]]:
        """Pop the last edit and return it, or None if nothing to undo."""
        if not self._undo_stack:
            return None
        self._undo_stack.pop()
        return self.edits.pop() if self.edits else None

    def undo_all(self) -> List[Dict[str, Any]]:
        """Clear all edits and return them (in application order)."""
        removed = list(self.edits)
        self.edits = []
        self._undo_stack = []
        return removed

    def reset(self) -> None:
        """Alias for undo_all (discards all edits, keeps baseline)."""
        self.undo_all()


# ---------------------------------------------------------------------------
# EditManager — manages all tracks and global undo
# ---------------------------------------------------------------------------

class EditManager:
    """Manages per-track edits with a global undo stack."""

    def __init__(self, sample_rate: int) -> None:
        self.sample_rate = int(sample_rate)
        self.tracks: Dict[str, TrackEditState] = {}
        # Global undo stack: list of (track_id, edit) tuples
        self._global_undo: List[tuple] = []

    def add_track(self, track_id: str, audio: np.ndarray) -> None:
        """Register a track with its baseline (unedited) audio."""
        if track_id in self.tracks:
            raise EditError(f"Track '{track_id}' already registered")
        self.tracks[track_id] = TrackEditState(
            track_id=track_id,
            baseline_audio=np.ascontiguousarray(audio, dtype=np.float64),
            sample_rate=self.sample_rate,
        )

    def apply_edit(self, edit: Dict[str, Any]) -> None:
        """Validate and apply an edit to its track."""
        validate_edit(edit)
        track_id = edit["track_id"]
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        self.tracks[track_id].apply_edit(edit)
        self._global_undo.append((track_id, copy.deepcopy(edit)))

    def undo(self) -> Optional[Dict[str, Any]]:
        """Pop the last global edit and return it, or None if nothing to undo."""
        if not self._global_undo:
            return None
        track_id, edit = self._global_undo.pop()
        # Remove from track's edit list (find and pop)
        if track_id in self.tracks:
            ts = self.tracks[track_id]
            # Remove the matching edit from the track's edits list
            for i, e in enumerate(ts.edits):
                if e == edit:
                    ts.edits.pop(i)
                    break
            # Pop the audio snapshot
            if ts._undo_stack:
                ts._undo_stack.pop()
        return edit

    def undo_all(self) -> List[Dict[str, Any]]:
        """Clear all global edits and return them."""
        removed = list(self._global_undo)
        self._global_undo = []
        # Clear all track edits
        for ts in self.tracks.values():
            ts.edits = []
            ts._undo_stack = []
        return removed

    def edit_count(self, track_id: str) -> int:
        """Return number of edits on a track."""
        return len(self.tracks.get(track_id, EditError).edits) if track_id in self.tracks else 0

    def get_baseline(self, track_id: str) -> np.ndarray:
        """Return the pristine audio for a track."""
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        return self.tracks[track_id].baseline_audio.copy()

    def get_audio(self, track_id: str) -> np.ndarray:
        """Return the current (edited) audio for a track."""
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        return self.tracks[track_id].current_audio.copy()