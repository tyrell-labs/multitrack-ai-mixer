"""R-043 (partial, CLI/state layer only): open/save/reopen/export and undo/redo.

Scope: deterministic CLI (`python -m mixer run [--plan]`) and the edits engine
(`mixer.edits.EditManager`). No GUI. Tiny scale: 2 s synthetic stems, 22050 Hz,
2 stems (drums + bass).

What the code actually provides (see docs/state-evidence.md):
  * persisted state is only `mix-plan.json`; `run --plan` re-renders from it.
  * the plan has per-track chain + gain_db and master.target_lufs; NO pan field.
  * `mixer set` is an applied-gain check on a sine and persists nothing.
  * EditManager has apply_edit / undo / undo_all / get_audio; it has NO redo and
    NO save/load of edit history. Redo is therefore tested by re-applying the
    undone edit dict, which is labelled as such in the test.
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from mixer.__main__ import validate_mix_plan  # noqa: E402
from mixer.edits import (  # noqa: E402
    EditManager,
    gain_edit,
    pan_edit,
    render_baseline,
    render_with_edits,
)
from mixer.loader import load_stem  # noqa: E402

SR = 22050
DURATION = 2
STEMS = ["drums.wav", "bass.wav"]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cli(*args: str) -> subprocess.CompletedProcess:
    """Run the CLI in a fresh process (no shared Python state)."""
    proc = subprocess.run(
        [sys.executable, "-m", "mixer", *args],
        cwd=str(REPO), capture_output=True, text=True, timeout=110,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    return proc


@pytest.fixture(scope="module")
def stems(tmp_path_factory) -> Path:
    """Generate a tiny synthetic session and keep 2 stems."""
    base = tmp_path_factory.mktemp("r043")
    src = base / "synth"
    _cli("synth", "--seed", "1", "--out", str(src), "--sr", str(SR),
         "--duration", str(DURATION))
    stems_dir = base / "stems"
    stems_dir.mkdir()
    for name in STEMS:
        shutil.copy(src / name, stems_dir / name)
    return stems_dir


def _render(stems_dir: Path, out: Path, plan: Path | None = None) -> Path:
    args = ["run", "--stems", str(stems_dir), "--out", str(out), "--sr", str(SR)]
    if plan is not None:
        args += ["--plan", str(plan)]
    _cli(*args)
    return out


def _input_fields(plan: dict) -> dict:
    """Fields the user controls. achieved_* are recomputed on every render."""
    return {
        "sample_rate": plan["sample_rate"],
        "tracks": [
            {"name": t["name"], "chain": t["chain"], "gain_db": t["gain_db"]}
            for t in plan["tracks"]
        ],
        "target_lufs": plan["master"]["target_lufs"],
    }


def _valid_wav(path: Path) -> dict:
    """Minimal RIFF/WAVE parser: returns format info, asserts non-empty data."""
    raw = path.read_bytes()
    assert raw[:4] == b"RIFF" and raw[8:12] == b"WAVE", path
    assert struct.unpack("<I", raw[4:8])[0] == len(raw) - 8, "RIFF size mismatch"
    pos, fmt, data_len = 12, None, 0
    while pos + 8 <= len(raw):
        cid = raw[pos:pos + 4]
        size = struct.unpack("<I", raw[pos + 4:pos + 8])[0]
        body = raw[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            tag, ch, rate, _, _, bits = struct.unpack("<HHIIHH", body[:16])
            fmt = {"format_tag": tag, "channels": ch, "rate": rate, "bits": bits}
        elif cid == b"data":
            data_len = size
        pos += 8 + size + (size & 1)
    assert fmt is not None, "no fmt chunk"
    assert data_len > 0, "empty data chunk"
    assert fmt["rate"] == SR
    return {**fmt, "data_bytes": data_len}


# ---------------------------------------------------------------------------
# a) save -> close -> reopen -> re-render is sample-identical
# ---------------------------------------------------------------------------

def test_a_reopen_rerender_is_sample_identical(stems, tmp_path):
    first = _render(stems, tmp_path / "first")
    state_file = tmp_path / "state.json"
    shutil.copy(first / "mix-plan.json", state_file)  # "save"
    hashes_first = {n: _sha(first / n) for n in ("mix.wav", "master.wav")}

    # "close" + "reopen": a brand-new process reads only the saved state.
    reopened = _render(stems, tmp_path / "reopened", plan=state_file)

    for name, h in hashes_first.items():
        assert _sha(reopened / name) == h, f"{name} differs after reopen"
    # The re-rendered plan must match the saved input fields exactly.
    saved = json.loads(state_file.read_text())
    again = json.loads((reopened / "mix-plan.json").read_text())
    assert _input_fields(again) == _input_fields(saved)


def test_a_second_reopen_is_stable(stems, tmp_path):
    first = _render(stems, tmp_path / "one")
    shutil.copy(first / "mix-plan.json", tmp_path / "s1.json")
    r2 = _render(stems, tmp_path / "two", plan=tmp_path / "s1.json")
    r3 = _render(stems, tmp_path / "three", plan=r2 / "mix-plan.json")
    assert _sha(r2 / "mix.wav") == _sha(r3 / "mix.wav") == _sha(first / "mix.wav")
    assert _sha(r2 / "master.wav") == _sha(r3 / "master.wav") == _sha(first / "master.wav")


# ---------------------------------------------------------------------------
# b) three edits -> save -> reopen -> state identical
# ---------------------------------------------------------------------------

def test_b_three_edits_survive_save_and_reopen(stems, tmp_path):
    base = _render(stems, tmp_path / "base")
    plan = json.loads((base / "mix-plan.json").read_text())

    # Edit 1: gain on track 1 (drums). Edit 2: EQ low shelf on track 2 (bass).
    # Edit 3: master target loudness.
    plan["tracks"][0]["gain_db"] = -3.0
    plan["tracks"][1]["chain"]["low_shelf_gain_db"] = 2.0
    plan["master"]["target_lufs"] = -16.0
    edited = tmp_path / "edited.json"
    edited.write_text(json.dumps(plan, indent=2, sort_keys=True))
    validate_mix_plan(plan)

    saved_before = json.loads(edited.read_text())

    # Save -> reopen in a fresh process -> save again.
    reopened = _render(stems, tmp_path / "reopen", plan=edited)
    reopened_plan = json.loads((reopened / "mix-plan.json").read_text())
    assert _input_fields(reopened_plan) == _input_fields(saved_before)

    # The three edits must be present, not silently dropped.
    assert reopened_plan["tracks"][0]["gain_db"] == -3.0
    assert reopened_plan["tracks"][1]["chain"]["low_shelf_gain_db"] == 2.0
    assert reopened_plan["master"]["target_lufs"] == -16.0

    # Saving the reopened state and reopening again is a fixed point.
    resaved = tmp_path / "resaved.json"
    shutil.copy(reopened / "mix-plan.json", resaved)
    again = _render(stems, tmp_path / "again", plan=resaved)
    assert _input_fields(json.loads((again / "mix-plan.json").read_text())) == \
        _input_fields(reopened_plan)
    assert _sha(again / "mix.wav") == _sha(reopened / "mix.wav")


def test_b_set_subcommand_persists_nothing(stems, tmp_path):
    """Documents the gap: `mixer set` does not write any state file."""
    before = set(p.name for p in tmp_path.iterdir())
    proc = subprocess.run(
        [sys.executable, "-m", "mixer", "set", "--track", "drums", "--gain-db", "-3"],
        cwd=str(tmp_path), capture_output=True, text=True, timeout=110,
    )
    assert set(p.name for p in tmp_path.iterdir()) == before
    assert proc.returncode in (0, 1)  # either outcome; the point is no state written


# ---------------------------------------------------------------------------
# c) export: mix.wav, master.wav, mix-plan.json, mix-plan.md
# ---------------------------------------------------------------------------

def test_c_export_files_and_validation(stems, tmp_path):
    out = _render(stems, tmp_path / "export")
    for name in ("mix.wav", "master.wav", "mix-plan.json", "mix-plan.md"):
        p = out / name
        assert p.exists() and p.stat().st_size > 0, name
    plan = json.loads((out / "mix-plan.json").read_text())
    validate_mix_plan(plan)  # raises on invalid
    assert len(plan["tracks"]) == len(STEMS)
    for wav in ("mix.wav", "master.wav"):
        info = _valid_wav(out / wav)
        # The 2-stem fixture (drums+bass) is mono; write_wav sets channels from the
        # audio shape, so the export is mono (1 ch), 22050 Hz, 16-bit.
        assert info["channels"] == 1 and info["rate"] == 22050 and info["bits"] == 16, info
        assert info["data_bytes"] > 0, info
    md = (out / "mix-plan.md").read_text()
    assert md.strip(), "empty plan markdown"


# ---------------------------------------------------------------------------
# d) undo / redo / undo_all with EditManager
# ---------------------------------------------------------------------------

def _fresh_manager(stems: Path) -> EditManager:
    mgr = EditManager(sample_rate=SR)
    for name in STEMS:
        sd = load_stem(stems / name, target_sr=SR)
        mgr.add_track(Path(name).stem, sd.audio.astype(np.float64))
    return mgr


def test_d_undo_redo_and_undo_all(stems):
    mgr = _fresh_manager(stems)
    tids = list(mgr.tracks)
    t1, t2 = tids[0], tids[1]
    baseline_mix = render_baseline(mgr).copy()
    baseline_t1 = mgr.get_audio(t1).copy()
    baseline_t2 = mgr.get_audio(t2).copy()

    e1 = gain_edit(t1, -3.0)
    e2 = pan_edit(t2, 0.5)
    e3 = gain_edit(t2, -6.0)
    mgr.apply_edit(e1)
    s1 = mgr.get_audio(t1).copy()
    mgr.apply_edit(e2)
    s2_t2 = mgr.get_audio(t2).copy()
    mgr.apply_edit(e3)
    s3_mix = render_with_edits(mgr).copy()
    s3_t1 = mgr.get_audio(t1).copy()
    s3_t2 = mgr.get_audio(t2).copy()
    assert mgr.edit_count(t1) == 1 and mgr.edit_count(t2) == 2

    # Edit 1 changed track 1; edit 3 changed track 2 further.
    assert not np.array_equal(s1, baseline_t1)
    assert not np.array_equal(s3_t2, s2_t2)

    # Undo #1 reverts edit 3 only (track 2 back to post-edit-2 state).
    assert mgr.undo(t2) is True
    assert np.array_equal(mgr.get_audio(t2), s2_t2)
    assert np.array_equal(mgr.get_audio(t1), s1)

    # Undo #2 reverts edit 2 (track 2 back to baseline).
    assert mgr.undo(t2) is True
    assert np.array_equal(mgr.get_audio(t2), baseline_t2)
    assert np.array_equal(mgr.get_audio(t1), s1)

    # "Redo once": EditManager has no redo. Re-applying the undone edit dict
    # (e2) reproduces the post-edit-2 state exactly. This is NOT engine redo.
    mgr.apply_edit(copy.deepcopy(e2))
    assert np.array_equal(mgr.get_audio(t2), s2_t2)

    # Full undo_all restores the baseline bit-identical to a fresh render.
    mgr.undo_all()
    fresh = _fresh_manager(stems)
    assert np.array_equal(render_baseline(mgr), render_baseline(fresh))
    for tid in tids:
        assert np.array_equal(mgr.get_audio(tid), fresh.get_audio(tid)), tid
    assert np.array_equal(mgr.get_audio(t1), baseline_t1)
    assert np.array_equal(mgr.get_audio(t2), baseline_t2)
    assert np.array_equal(render_baseline(mgr), baseline_mix)
    # Sanity: the post-edit render really differs from baseline.
    assert not np.array_equal(s3_mix, baseline_mix)
    assert s3_t1 is not None


def test_d_undo_on_empty_stack_returns_false(stems):
    mgr = _fresh_manager(stems)
    t1 = list(mgr.tracks)[0]
    assert mgr.undo(t1) is False
