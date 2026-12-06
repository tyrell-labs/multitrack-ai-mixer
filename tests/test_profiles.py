"""Tests for mixer/profiles.py (R-024)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from mixer.profiles import (
    Profile,
    get_active,
    load_active,
    new_song_gains,
    save_active,
    set_active,
)

# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

_TMP_DIR = Path(__file__).resolve().parent / "_tmp_profiles"


def _clean_tmp() -> None:
    if _TMP_DIR.exists():
        for p in _TMP_DIR.iterdir():
            p.unlink()
        _TMP_DIR.rmdir()


@pytest.fixture(autouse=True)
def _reset_active():
    """Ensure each test starts with no active profile."""
    from mixer import profiles as _p
    _p._ACTIVE_PROFILE = None
    yield
    _p._ACTIVE_PROFILE = None
    _clean_tmp()


# ---------------------------------------------------------------------------
# Profile dataclass basics
# ---------------------------------------------------------------------------

def test_default_profile():
    p = Profile()
    assert p.instrument_offsets == {}
    assert p.target_loudness is None
    assert p.master_gain_db == 0.0


def test_empty_profile_uses_all_instruments():
    p = Profile.empty()
    from mixer.synth import INSTRUMENTS
    for inst in INSTRUMENTS:
        assert p.offset_for(inst) == 0.0


def test_learn_offset_accumulates():
    p = Profile.empty()
    p.learn_offset("bass", 2.0)
    assert p.offset_for("bass") == 2.0
    p.learn_offset("bass", -1.5)
    assert abs(p.offset_for("bass") - 0.5) < 1e-12


def test_learn_offset_clamped():
    p = Profile.empty()
    p.learn_offset("drums", 50.0)
    assert p.offset_for("drums") == 12.0
    p.learn_offset("keys", -50.0)
    assert p.offset_for("keys") == -12.0


def test_learn_offset_unknown_instrument():
    p = Profile.empty()
    with pytest.raises(ValueError):
        p.learn_offset("not-an-instrument", 1.0)


def test_offset_for_missing_returns_zero():
    p = Profile.empty()
    assert p.offset_for("guitar-lead") == 0.0


# ---------------------------------------------------------------------------
# Serialisation round-trip
# ---------------------------------------------------------------------------

def test_to_dict_round_trip():
    p = Profile.empty()
    p.learn_offset("bass", 3.5)
    p.target_loudness = -14.0
    p.master_gain_db = 1.0
    d = p.to_dict()
    assert d["version"] == 1
    assert abs(d["instrument_offsets"]["bass"] - 3.5) < 1e-12
    assert abs(d["target_loudness"] - (-14.0)) < 1e-12
    assert abs(d["master_gain_db"] - 1.0) < 1e-12

    p2 = Profile.from_dict(d)
    assert abs(p2.offset_for("bass") - 3.5) < 1e-12
    assert abs(p2.target_loudness - (-14.0)) < 1e-12
    assert abs(p2.master_gain_db - 1.0) < 1e-12


def test_from_dict_filters_unknown_instruments():
    d = {
        "version": 1,
        "instrument_offsets": {"bass": 2.0, "saxophone": 99.0},
        "target_loudness": -14.0,
        "master_gain_db": 1.0,
    }
    p = Profile.from_dict(d)
    assert "saxophone" not in p.instrument_offsets
    assert abs(p.offset_for("bass") - 2.0) < 1e-12


def test_from_dict_bad_version():
    with pytest.raises(ValueError):
        Profile.from_dict({"version": 2, "instrument_offsets": {}})


def test_from_dict_not_dict():
    with pytest.raises(ValueError):
        Profile.from_dict([1, 2, 3])  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# File save / load
# ---------------------------------------------------------------------------

def test_save_and_load_roundtrip(tmp_path):
    p = Profile.empty()
    p.learn_offset("pad", -2.25)
    p.target_loudness = -16.0
    p.master_gain_db = 0.5
    path = tmp_path / "p.json"
    p.save(path)

    p2 = Profile.load(path)
    assert abs(p2.offset_for("pad") - (-2.25)) < 1e-12
    assert abs(p2.target_loudness - (-16.0)) < 1e-12
    assert abs(p2.master_gain_db - 0.5) < 1e-12

    # file validates against schema
    raw = json.loads(path.read_text())
    assert raw["version"] == 1


# ---------------------------------------------------------------------------
# Active profile / new song
# ---------------------------------------------------------------------------

def test_new_song_no_active_profile_returns_copy():
    base = {"drums": 0.0, "bass": 0.0}
    out = new_song_gains(base)
    assert out == {"drums": 0.0, "bass": 0.0}
    assert out is not base


def test_new_song_applies_active_profile_offsets():
    p = Profile.empty()
    p.learn_offset("bass", -3.0)
    p.learn_offset("drums", 1.0)
    set_active(p)

    base = {"drums": 0.0, "bass": 0.0, "keys": 0.0}
    out = new_song_gains(base)
    assert abs(out["drums"] - 1.0) < 1e-12
    assert abs(out["bass"] - (-3.0)) < 1e-12
    assert abs(out["keys"] - 0.0) < 1e-12


def test_new_song_clamps_to_range():
    p = Profile.empty()
    p.learn_offset("guitar-lead", 50.0)  # clamped to +12
    set_active(p)
    base = {"guitar-lead": 10.0}
    out = new_song_gains(base)
    assert abs(out["guitar-lead"] - 12.0) < 1e-12


def test_get_active_set_active():
    p = Profile.empty()
    set_active(p)
    assert get_active() is p


# ---------------------------------------------------------------------------
# Show / reset
# ---------------------------------------------------------------------------

def test_show_output():
    p = Profile.empty()
    p.learn_offset("bass", 2.5)
    p.target_loudness = -14.0
    text = p.show()
    assert "bass" in text
    assert "+2.50" in text
    assert "-14.0" in text


def test_reset():
    p = Profile.empty()
    p.learn_offset("bass", 5.0)
    p.target_loudness = -14.0
    p.master_gain_db = 3.0
    p.reset()
    assert p.offset_for("bass") == 0.0
    assert p.target_loudness is None
    assert p.master_gain_db == 0.0


def test_save_active_no_profile_raises(tmp_path):
    with pytest.raises(RuntimeError):
        save_active(tmp_path / "p.json")


def test_save_active_then_load_active(tmp_path):
    p = Profile.empty()
    p.learn_offset("keys", 1.5)
    set_active(p)
    path = tmp_path / "active.json"
    save_active(path)
    p2 = load_active(path)
    assert abs(p2.offset_for("keys") - 1.5) < 1e-12
    assert get_active() is p2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
