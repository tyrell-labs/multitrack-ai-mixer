"""Mixer profiles (R-024). Album preferences carried across songs.

A profile stores per-instrument-class learned gain offsets, a target
loudness, and a master gain offset.  When a new song starts, the profile
is loaded and its offsets are applied to the initial mix state.  Learned
offsets can be shown (displayed as a table) and reset to zero.

Only stdlib + numpy.  Offline and deterministic.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from .synth import INSTRUMENTS

# Module-level active profile: the one applied to new songs.
_ACTIVE_PROFILE: Optional["Profile"] = None


@dataclass
class Profile:
    """Per-instrument-class learned offsets and global settings.

    Attributes
    ----------
    instrument_offsets : dict[str, float]
        Gain offset in dB per instrument class (keys from INSTRUMENTS).
    target_loudness : float or None
        Target loudness in LUFS (k-weighting-lite).
    master_gain_db : float
        Global master gain offset in dB.
    """
    instrument_offsets: Dict[str, float] = field(default_factory=dict)
    target_loudness: Optional[float] = None
    master_gain_db: float = 0.0

    # ------------------------------------------------------------------
    # Construction helpers
    # ------------------------------------------------------------------
    @classmethod
    def empty(cls) -> "Profile":
        """Return a profile with zero offsets everywhere."""
        return cls(
            instrument_offsets={inst: 0.0 for inst in INSTRUMENTS},
            target_loudness=None,
            master_gain_db=0.0,
        )

    # ------------------------------------------------------------------
    # Validation / serialisation
    # ------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        """Serialise to a plain dict (matches profile.schema.json)."""
        return {
            "version": 1,
            "instrument_offsets": dict(self.instrument_offsets),
            "target_loudness": self.target_loudness,
            "master_gain_db": self.master_gain_db,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Profile":
        """Build a Profile from a dict, with light validation."""
        if not isinstance(data, dict):
            raise ValueError("profile data must be a dict")
        if data.get("version") != 1:
            raise ValueError(f"unsupported profile version: {data.get('version')!r}")
        offsets = data.get("instrument_offsets", {})
        if not isinstance(offsets, dict):
            raise ValueError("instrument_offsets must be a dict")
        # Coerce values to float and keep only known instruments.
        clean: Dict[str, float] = {}
        for k, v in offsets.items():
            if k in INSTRUMENTS:
                clean[k] = float(v)
        return cls(
            instrument_offsets=clean,
            target_loudness=data.get("target_loudness"),
            master_gain_db=float(data.get("master_gain_db", 0.0)),
        )

    # ------------------------------------------------------------------
    # I/O
    # ------------------------------------------------------------------
    @classmethod
    def load(cls, path: Path | str) -> "Profile":
        """Load a profile from a JSON file."""
        path = Path(path)
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return cls.from_dict(data)

    def save(self, path: Path | str) -> None:
        """Save this profile to a JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=2, sort_keys=True)
            fh.write("\n")

    # ------------------------------------------------------------------
    # Learning / applying
    # ------------------------------------------------------------------
    def learn_offset(self, instrument: str, delta_db: float) -> None:
        """Accumulate a learned offset for one instrument class.

        The offset is clamped to +/- 12 dB to avoid runaway values.
        """
        if instrument not in INSTRUMENTS:
            raise ValueError(f"unknown instrument class: {instrument!r}")
        cur = self.instrument_offsets.get(instrument, 0.0)
        new = cur + float(delta_db)
        self.instrument_offsets[instrument] = max(-12.0, min(12.0, new))

    def offset_for(self, instrument: str) -> float:
        """Return the learned offset (dB) for an instrument class."""
        return self.instrument_offsets.get(instrument, 0.0)

    def apply_to_track_gains(self, gains_db: Dict[str, float]) -> Dict[str, float]:
        """Return a new dict with this profile's offsets added to track gains.

        Parameters
        ----------
        gains_db : dict[str, float]
            Map of track_id -> current gain in dB.

        Returns
        -------
        dict[str, float]
            New dict with offsets applied (clamped to [-60, +12]).
        """
        out: Dict[str, float] = {}
        for tid, g in gains_db.items():
            # Track ids look like "bass", "drums", etc.; extract class.
            cls_name = tid.split("_")[0] if "_" in tid else tid
            off = self.offset_for(cls_name)
            out[tid] = max(-60.0, min(12.0, float(g) + off))
        return out

    # ------------------------------------------------------------------
    # Display / reset
    # ------------------------------------------------------------------
    def show(self) -> str:
        """Return a human-readable table of learned offsets."""
        lines = ["Profile offsets (dB):"]
        lines.append(f"  target_loudness : {self.target_loudness}")
        lines.append(f"  master_gain_db  : {self.master_gain_db}")
        lines.append("  per-instrument  :")
        for inst in INSTRUMENTS:
            off = self.instrument_offsets.get(inst, 0.0)
            lines.append(f"    {inst:<12s} {off:+6.2f}")
        return "\n".join(lines)

    def reset(self) -> None:
        """Reset all learned offsets and global settings to defaults."""
        self.instrument_offsets = {inst: 0.0 for inst in INSTRUMENTS}
        self.target_loudness = None
        self.master_gain_db = 0.0


# ----------------------------------------------------------------------
# Active-profile module functions
# ----------------------------------------------------------------------
def set_active(profile: Profile) -> None:
    """Set the module-level active profile."""
    global _ACTIVE_PROFILE
    _ACTIVE_PROFILE = profile


def get_active() -> Optional[Profile]:
    """Return the current active profile (or None)."""
    return _ACTIVE_PROFILE


def load_active(path: Path | str) -> Profile:
    """Load a profile from disk and make it the active profile."""
    prof = Profile.load(path)
    set_active(prof)
    return prof


def save_active(path: Path | str) -> None:
    """Save the active profile to disk.  Raises if none is active."""
    if _ACTIVE_PROFILE is None:
        raise RuntimeError("no active profile to save")
    _ACTIVE_PROFILE.save(path)


def new_song_gains(base_gains_db: Dict[str, float]) -> Dict[str, float]:
    """Compute starting track gains for a new song from the active profile.

    If no profile is active, returns a copy of *base_gains_db* unchanged.
    """
    if _ACTIVE_PROFILE is None:
        return dict(base_gains_db)
    return _ACTIVE_PROFILE.apply_to_track_gains(base_gains_db)
