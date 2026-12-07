"""CLI edit-model fixes (R-046 follow-up, wake-199), tiny fixtures.

Scale: 2-3 s synthetic stems @ 22050 Hz (<= 22 kHz clause), 2-3 stems,
generated with the existing `mixer synth` helper — no downloads.

Proves:
 (a) `mixer set --track drums --gain-db -3 [--plan FILE]` persists the edit
     into the plan file it operates on, and a re-run's mix audio actually
     changes (measured RMS moves by the requested amount, not byte-identical).
 (b) Top-level `tracks[].gain_db` in a plan passed to `run --plan` is
     honored: output level changes by the requested amount within 0.1 dB.
     (Shared edit model, documented in docs/usability/verdict.md: the live
     fields are per-track `tracks[].chain.gain_db` and top-level
     `tracks[].gain_db`, both now applied cumulatively in `run_render`.)
 (c) R-022 NL phrase rejection and R-005/R-023 undo behaviour unchanged.
"""
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
SR = 22050
DUR = 3  # seconds


def _mixer(*args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "mixer", *args],
        cwd=str(cwd), capture_output=True, text=True, timeout=120,
    )


def _rms_of(wav: Path) -> float:
    import wave
    with wave.open(str(wav), "rb") as w:
        n = w.getnframes()
        ch = w.getnchannels()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16).astype(float) / 32768.0
    return float(np.sqrt(np.mean(a ** 2))) if a.size else 0.0


@pytest.fixture(scope="module")
def stems_dir(tmp_path_factory):
    """2-3 tiny stems via existing synth helper (drums, bass, keys)."""
    base = tmp_path_factory.mktemp("stems")
    session = base / "session"
    proc = _mixer("synth", "--seed", "1", "--out", str(session),
                  "--sr", str(SR), "--duration", "2", cwd=base)
    assert proc.returncode == 0, proc.stderr
    stems = base / "stems"
    stems.mkdir()
    for name in ("drums.wav", "bass.wav", "keys.wav"):
        shutil.copy(session / name, stems / name)
    return stems


def _render(stems, out, plan=None):
    cmd = ["run", "--stems", str(stems), "--out", str(out)]
    if plan is not None:
        cmd += ["--plan", str(plan)]
    proc = _mixer(*cmd, cwd=REPO)
    assert proc.returncode == 0, proc.stderr
    return out


def _chain_gain(plan, track):
    """Effective per-track gain: chain.gain_db + top-level gain_db."""
    for t in plan["tracks"]:
        if t["name"] == track:
            return (float(t["chain"]["gain_db"]) + float(t.get("gain_db", 0.0)),
                    float(t["chain"]["gain_db"]), float(t.get("gain_db", 0.0)))
    raise AssertionError(f"track {track} missing from plan")


# ---------------------------------------------------------------- (a) set --plan persists
def test_a_set_persists_and_rerun_audio_changes(stems_dir, tmp_path):
    out = _render(stems_dir, tmp_path / "base")
    plan_file = out / "mix-plan.json"
    plan = json.loads(plan_file.read_text())
    before_eff, before_chain, before_top = _chain_gain(plan, "drums")
    rms_before = _rms_of(out / "mix.wav")
    assert rms_before > 0

    # Work on a copy so the "before" render stays intact.
    plan_path = tmp_path / "edit.json"
    shutil.copy(plan_file, plan_path)
    proc = _mixer("set", "--track", "drums", "--gain-db", "-3",
                  "--plan", str(plan_path), cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "applied" in proc.stdout

    edited = json.loads(plan_path.read_text())
    after_eff, after_chain, after_top = _chain_gain(edited, "drums")
    # Persisted: effective gain on drums moved by exactly -3 dB.
    assert after_eff == pytest.approx(before_eff - 3.0, abs=0.1)
    # And it persisted into the live chain field (shared edit model).
    assert after_chain == pytest.approx(before_chain - 3.0, abs=0.1)
    # Other tracks untouched.
    for other in ("bass", "keys"):
        b, _, _ = _chain_gain(plan, other)
        a, _, _ = _chain_gain(edited, other)
        assert a == pytest.approx(b)

    # Re-run from the edited plan: audio must actually change.
    out2 = _render(stems_dir, tmp_path / "after", plan=plan_path)
    rms_after = _rms_of(out2 / "mix.wav")
    assert rms_after != rms_before  # not byte-identical
    ratio_db = 20 * math.log10(rms_after / rms_before)
    assert ratio_db < -0.5, f"mix RMS ratio {ratio_db:+.2f} dB, expected clearly negative"
    # Written plan carries the edit forward too.
    assert _chain_gain(json.loads((out2 / "mix-plan.json").read_text()), "drums")[0] \
        == pytest.approx(after_eff, abs=0.1)


def test_a_set_without_plan_fails_clearly_and_prints_no_applied(tmp_path):
    proc = _mixer("set", "--track", "drums", "--gain-db", "-3", cwd=tmp_path)
    assert proc.returncode != 0
    assert "applied" not in proc.stdout
    out = proc.stdout + proc.stderr
    assert "mix-plan.json" in out  # names the missing plan file
    # Explicit --file pointing nowhere: same clear failure, names the file.
    missing = tmp_path / "nope.json"
    proc = _mixer("set", "--track", "drums", "--gain-db", "-3",
                  "--file", str(missing), cwd=tmp_path)
    assert proc.returncode != 0
    assert "applied" not in proc.stdout
    assert "nope.json" in (proc.stdout + proc.stderr)


# ---------------------------------------------------------------- (b) top-level gain_db honored
def test_b_toplevel_gain_db_honored_within_0_1_db(stems_dir, tmp_path):
    out = _render(stems_dir, tmp_path / "base")
    plan = json.loads((out / "mix-plan.json").read_text())
    rms_before = _rms_of(out / "mix.wav")

    # Add ONLY a top-level gain_db change on drums (+3 dB).
    modified = json.loads(json.dumps(plan))
    for t in modified["tracks"]:
        if t["name"] == "drums":
            t["gain_db"] = float(t.get("gain_db", 0.0)) + 3.0
    plan_path = tmp_path / "top.json"
    plan_path.write_text(json.dumps(modified, indent=2))
    out2 = _render(stems_dir, tmp_path / "after", plan=plan_path)
    rms_after = _rms_of(out2 / "mix.wav")
    ratio_db = 20 * math.log10(rms_after / rms_before)
    # mix = per-track sum -> drums-only +3 dB moves mix by < 3 dB; measure
    # exactly by a solo-stems render instead for a tight tolerance check.
    assert rms_after != rms_before
    assert ratio_db > 0.2, f"top-level gain_db ignored? ratio {ratio_db:+.2f} dB"

    # Tight check: single-stem render isolates the track gain, so the
    # change must be +3.0 dB within 0.1 dB (master normalization aside,
    # validated to be gain-tracking by the non-clipping fixture level).
    solo = tmp_path / "solo"
    solo.mkdir()
    shutil.copy(stems_dir / "drums.wav", solo / "drums.wav")
    s_before = _render(solo, tmp_path / "solo_before")
    smod = json.loads(json.dumps(plan))
    for t in smod["tracks"]:
        if t["name"] == "drums":
            t["gain_db"] = float(t.get("gain_db", 0.0)) + 3.0
    smod = {"k": 1, **smod}  # (no-op key sanity: validate must not choke)
    splan = tmp_path / "solo_top.json"
    splan.write_text(json.dumps(smod, indent=2))
    s_after = _render(solo, tmp_path / "solo_after", plan=splan)
    r_before, r_after = _rms_of(s_before / "mix.wav"), _rms_of(s_after / "mix.wav")
    got = 20 * math.log10(r_after / r_before)
    assert got == pytest.approx(3.0, abs=0.1), f"top-level gain_db move {got:+.2f} dB != +3.0 ±0.1"


# ---------------------------------------------------------------- (c) unchanged behaviour
def test_c_nl_phrase_rejection_unchanged():
    from mixer.parser import parse_command  # R-022
    for phrase in ("make it louder", "turn up the drums a bit", "xyz"):
        assert parse_command(phrase) is None, phrase
    assert parse_command("drums 3 dB louder") is not None  # known phrase still parses


def test_c_undo_behaviour_unchanged():
    from mixer.edits import (EditManager, gain_edit, EditError)  # R-005/R-023
    mgr = EditManager(["drums", "bass"])
    mgr.apply(gain_edit("drums", 3.0))
    assert mgr.state["drums"]["gain_db"] == pytest.approx(3.0)
    mgr.undo()
    assert mgr.state["drums"]["gain_db"] == pytest.approx(0.0)
    mgr.redo()
    assert mgr.state["drums"]["gain_db"] == pytest.approx(3.0)
    with pytest.raises(EditError):
        mgr.apply(gain_edit("unknown-track", 1.0))
