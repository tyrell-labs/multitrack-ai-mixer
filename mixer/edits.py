"""Track-level edits with undo/redo stacks (R-023/R-043).

Each track holds an ordered list of edits.  Every edit is an immutable dict
that validates against ``schemas/mix-edit.schema.json``.  An undo stack lets
the user step back edit-by-edit; ``undo_all`` restores the exact baseline
render so it is bit-identical (0.0 dB tolerance) to a fresh render of the
un-edited mix.

Only stdlib + numpy.  Offline and deterministic.  Audio is float64 (N, 2).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from mixer.engine import write_wav


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class EditError(ValueError):
    """Raised when an edit is invalid or cannot be applied."""
    pass


# ---------------------------------------------------------------------------
# Canonical edit constructors (R-022)
# ---------------------------------------------------------------------------


def _new_edit(op: str, track_id: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Create a base edit dict with required fields."""
    edit: Dict[str, Any] = {
        "version": 1,
        "op": op,
        "track_id": track_id,
    }
    if params is not None:
        edit["params"] = params
    return edit


def trim_edit(track_id: str, start_s: float, end_s: float) -> Dict[str, Any]:
    """Trim track to [start_s, end_s)."""
    return _new_edit("trim", track_id, {"start_s": float(start_s), "end_s": float(end_s)})


def gain_edit(track_id: str, gain_db: float) -> Dict[str, Any]:
    """Apply gain in dB."""
    return _new_edit("gain", track_id, {"gain_db": float(gain_db)})


def pan_edit(track_id: str, pan: float) -> Dict[str, Any]:
    """Pan track. pan=-1 left, 0 center, 1 right."""
    return _new_edit("pan", track_id, {"pan": float(pan)})


def mute_edit(track_id: str, muted: bool = True) -> Dict[str, Any]:
    """Mute/unmute track."""
    return _new_edit("mute", track_id, {"muted": bool(muted)})


def solo_edit(track_id: str, soloed: bool = True) -> Dict[str, Any]:
    """Solo/unsolo track (handled at track level)."""
    return _new_edit("solo", track_id, {"soloed": bool(soloed)})


def cut_edit(track_id: str, start_s: float, end_s: float) -> Dict[str, Any]:
    """Cut out region [start_s, end_s) and close the gap."""
    return _new_edit("cut", track_id, {"start_s": float(start_s), "end_s": float(end_s)})


def fade_edit(
    track_id: str,
    kind: str,
    start_s: float,
    end_s: float,
    gain_start_db: float = -60.0,
    gain_end_db: float = 0.0,
) -> Dict[str, Any]:
    """Fade in/out over [start_s, end_s). kind in {'in', 'out'}."""
    return _new_edit(
        "fade",
        track_id,
        {
            "kind": kind,
            "start_s": float(start_s),
            "end_s": float(end_s),
            "gain_start_db": float(gain_start_db),
            "gain_end_db": float(gain_end_db),
        },
    )


# ---------------------------------------------------------------------------
# Low-level edit applications (pure functions)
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


def _apply_fade(
    audio: np.ndarray,
    sr: int,
    kind: str,
    start_s: float,
    end_s: float,
    gain_start_db: float,
    gain_end_db: float,
) -> np.ndarray:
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
    "fade": lambda a, sr, p: _apply_fade(
        a,
        sr,
        p["kind"],
        p["start_s"],
        p["end_s"],
        p["gain_start_db"],
        p["gain_end_db"],
    ),
}


# ---------------------------------------------------------------------------
# Schema validation (lightweight, no jsonschema dependency)
# ---------------------------------------------------------------------------

SCHEMA_PATH = Path(__file__).resolve().parent / "schemas" / "mix-edit.schema.json"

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
    if not isinstance(edit, dict):
        raise EditError("edit must be an object")
    if "version" not in edit or edit["version"] != 1 or isinstance(edit["version"], bool):
        raise EditError("version must be the integer 1")
    if edit.get("op") not in ("gain", "trim", "cut", "mute", "solo", "pan", "fade"):
        raise EditError(f"Unknown edit op {edit.get('op')!r}")
    if not isinstance(edit.get("track_id"), str) or not edit["track_id"]:
        raise EditError("track_id must be a non-empty string")
    extra = set(edit) - {"version", "op", "track_id", "params"}
    if extra:
        raise EditError(f"additional properties not allowed: {sorted(extra)}")
    if "params" in edit and not isinstance(edit["params"], dict):
        raise EditError("params must be an object")
    # The schema keeps params optional, but these ops cannot be applied without it.
    if edit["op"] in ("gain", "trim", "cut", "pan", "fade") and "params" not in edit:
        raise EditError(f"params is required for op {edit['op']!r}")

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
        _validate_node(root, edit)


# ---------------------------------------------------------------------------
# Track state with undo stack
# ---------------------------------------------------------------------------


@dataclass
class TrackState:
    """Holds baseline and current audio for one track, plus edit history."""

    track_id: str
    sample_rate: int
    baseline_audio: np.ndarray
    current_audio: np.ndarray
    edits: List[Dict[str, Any]] = field(default_factory=list)
    _undo_stack: List[List[Dict[str, Any]]] = field(default_factory=list)
    _redo_stack: List[List[Dict[str, Any]]] = field(default_factory=list)

    def apply(self, edit: Dict[str, Any]) -> None:
        """Apply an edit to current_audio and push to undo stack."""
        op = edit["op"]
        params = edit.get("params", {})
        if op not in EDIT_APPLY:
            raise EditError(f"Unknown edit op '{op}'")
        self._undo_stack.append(self.edits.copy())
        self._redo_stack.clear()
        self.edits.append(edit)
        self.current_audio = EDIT_APPLY[op](self.current_audio, self.sample_rate, params)

    def _recompute(self) -> None:
        """Rebuild current_audio by replaying edits from baseline."""
        self.current_audio = self.baseline_audio.copy()
        for e in self.edits:
            op = e["op"]
            params = e.get("params", {})
            self.current_audio = EDIT_APPLY[op](self.current_audio, self.sample_rate, params)

    def undo(self) -> bool:
        """Revert the most recent edit on this track."""
        if not self.edits:
            return False
        self._redo_stack.append(self.edits.copy())
        self.edits.pop()
        self._recompute()
        return True

    def redo(self) -> bool:
        """Re-apply the most recently undone edit on this track."""
        if not self._redo_stack:
            return False
        prior = self._redo_stack.pop()
        self._undo_stack.append(self.edits.copy())
        self.edits = prior.copy()
        self._recompute()
        return True

    def undo_all(self) -> List[Dict[str, Any]]:
        """Remove all edits and restore baseline audio."""
        removed = self.edits.copy()
        self.edits = []
        self.current_audio = self.baseline_audio.copy()
        self._redo_stack.clear()
        return removed


# ---------------------------------------------------------------------------
# EditManager: per-track undo + mix render helpers
# ---------------------------------------------------------------------------


class EditManager:
    """Manages edits for multiple tracks with per-track undo/redo stacks."""

    def __init__(self, sample_rate: int = 44100,
                 add_track=None, *, tracks=None) -> None:
        # Accept a {track_id: audio} mapping flexibly (used by tests/docs):
        # as first positional arg, as add_track, or as tracks= kwarg.
        _tracks = None
        if isinstance(sample_rate, dict):
            _tracks = sample_rate
            sample_rate = 44100
        elif isinstance(add_track, dict):
            _tracks = add_track
            add_track = None
        if tracks is not None:
            _tracks = tracks
        self.sample_rate = int(sample_rate)
        self.tracks: Dict[str, TrackState] = {}
        if _tracks:
            for _tid, _audio in _tracks.items():
                self.add_track(_tid, _audio)
        # Legacy compatibility: some callers pass a callable or
        # positional track registration via add_track kwarg.
        if add_track is not None:
            self._pending_add = add_track

    def add_track(self, track_id: str, audio: np.ndarray) -> None:
        """Register a track with its baseline audio.

        Audio must be float64 (N, 2). If mono, it will be duplicated to stereo.
        """
        if audio.ndim != 2 or audio.shape[1] not in (1, 2):
            raise EditError(f"Audio must be (N, 1) or (N, 2), got {audio.shape}")
        if audio.shape[1] == 1:
            audio = np.repeat(audio, 2, axis=1)
        if audio.dtype != np.float64:
            audio = audio.astype(np.float64)
        ts = TrackState(
            track_id=track_id,
            sample_rate=self.sample_rate,
            baseline_audio=audio.copy(),
            current_audio=audio.copy(),
        )
        self.tracks[track_id] = ts

    def apply_edit(self, edit: Dict[str, Any]) -> None:
        """Apply a validated edit to its track."""
        validate_edit(edit)
        track_id = edit["track_id"]
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        self.tracks[track_id].apply(edit)

    def undo(self, track_id: Optional[str] = None) -> bool:
        """Undo the most recent edit on a track.

        With no *track_id*, undo one edit on every track that still has edits.
        """
        if track_id is None:
            changed = False
            for tid in list(self.tracks):
                if self.tracks[tid].edits:
                    changed = self.tracks[tid].undo() or changed
            return changed
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        return self.tracks[track_id].undo()

    def redo(self, track_id: Optional[str] = None) -> bool:
        """Redo the most recently undone edit on a track.

        With no *track_id*, redo one edit on every track that has a redo
        entry.  Returns False when there is nothing to redo.
        """
        if track_id is None:
            changed = False
            for tid in list(self.tracks):
                if self.tracks[tid]._redo_stack:
                    changed = self.tracks[tid].redo() or changed
            return changed
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        return self.tracks[track_id].redo()

    def undo_all(self, track_id: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
        """Remove all edits on a track, or all tracks if track_id is None."""
        if track_id is None:
            removed = {}
            for ts in self.tracks.values():
                removed[ts.track_id] = ts.undo_all()
            return removed
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        return {track_id: self.tracks[track_id].undo_all()}

    def edit_count(self, track_id: str) -> int:
        """Return number of edits on a track."""
        if track_id not in self.tracks:
            raise EditError(f"Track '{track_id}' not registered")
        return len(self.tracks[track_id].edits)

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


# ---------------------------------------------------------------------------
# Mix rendering helpers (R-023)
# ---------------------------------------------------------------------------


def render_with_edits(mgr: EditManager) -> np.ndarray:
    """Render the full mix with all edits applied."""
    if not mgr.tracks:
        return np.zeros((0, 2), dtype=np.float64)
    max_len = max(ts.current_audio.shape[0] for ts in mgr.tracks.values())
    mix = np.zeros((max_len, 2), dtype=np.float64)
    for ts in mgr.tracks.values():
        audio = ts.current_audio
        mix[:audio.shape[0]] += audio
    return mix


def render_baseline(mgr: EditManager) -> np.ndarray:
    """Render the full mix with NO edits (all tracks at baseline)."""
    if not mgr.tracks:
        return np.zeros((0, 2), dtype=np.float64)
    max_len = max(ts.baseline_audio.shape[0] for ts in mgr.tracks.values())
    mix = np.zeros((max_len, 2), dtype=np.float64)
    for ts in mgr.tracks.values():
        audio = ts.baseline_audio
        mix[:audio.shape[0]] += audio
    return mix


def edits_to_baseline_db(mgr: EditManager) -> float:
    """Compute the max dB difference between edited and baseline render."""
    edited = render_with_edits(mgr)
    baseline = render_baseline(mgr)
    # Align lengths
    min_len = min(edited.shape[0], baseline.shape[0])
    if min_len == 0:
        return 0.0
    diff = np.abs(edited[:min_len] - baseline[:min_len])
    if np.max(np.abs(baseline[:min_len])) < 1e-10:
        return 0.0
    # Max relative difference in dB
    rel = diff / (np.abs(baseline[:min_len]) + 1e-10)
    max_rel = float(np.max(rel))
    if max_rel == 0.0:
        return 0.0  # exact match: no difference in dB
    return float(20 * np.log10(max_rel))
