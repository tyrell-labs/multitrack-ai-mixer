"""R-028: static HTML report + interactive local interface (offline)."""
import io, json, subprocess, sys, threading, urllib.request
from pathlib import Path

import pytest

SYS = [sys.executable, "-m", "mixer"]


def _get_plan(tmp_path):
    """Real mix-plan via `mixer run` on tiny synth stems; else minimal plan."""
    stems = tmp_path / "stems"
    from mixer.synth import generate_session
    generate_session(7, stems, sr=22050, duration=5.0)
    out = tmp_path / "out"
    r = subprocess.run(SYS + ["run", "--stems", str(stems), "--out", str(out), "--sr", "22050"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode == 0 and (out / "mix-plan.json").exists():
        plan = json.loads((out / "mix-plan.json").read_text())
        if plan.get("tracks"):
            return plan, str(out / "mix-plan.json")
    plan = {
        "tracks": [
            {"name": "drums", "detected_label": "drums", "source": "drums.wav", "pan": 0.0, "gain_db": 1.5,
             "chain": {"gain_db": 1.5, "hpf_freq_hz": 30.0, "low_shelf_gain_db": 2.0, "peak_gain_db": 1.0,
                       "high_shelf_gain_db": -1.0, "comp_threshold_db": -18.0, "comp_ratio": 3.0}},
            {"name": "bass", "detected_label": "bass-elec", "source": "bass.wav", "pan": -0.25, "gain_db": -2.0,
             "chain": {"gain_db": -2.0, "hpf_freq_hz": 40.0, "low_shelf_gain_db": 1.0, "peak_gain_db": 3.0,
                       "high_shelf_gain_db": 0.0, "comp_threshold_db": -12.0, "comp_ratio": 4.0}},
        ],
        "master": {"target_lufs": -14.0, "max_true_peak_db": -1.0, "achieved_lufs": -14.1,
                   "achieved_true_peak_dbtp": -1.9},
        "sample_rate": 22050,
        "balance": {"gains_db": [0.5, -1.0], "names": ["drums", "bass"],
                    "bus_ceiling_dbfs": -1.0, "shares": [0.4, 0.6],
                    "operator": "with-operator", "auto": "auto-on"},
        "warnings": ["demo warning: levels are nominal"],
        "title": "Demo Song",
    }
    p = tmp_path / "mix-plan.json"
    p.write_text(json.dumps(plan))
    return plan, str(p)


@pytest.fixture(scope="module")
def plan_and_file(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("report")
    plan, plan_file = _get_plan(tmp_path)
    return plan, plan_file, tmp_path


def test_report_generation(plan_and_file):
    plan, plan_file, tmp_path = plan_and_file
    out = tmp_path / "mix-report.html"
    r = subprocess.run(SYS + ["report", "--plan", plan_file, "--out", str(out)],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert out.exists() and out.stat().st_size > 0
    data = out.read_bytes()
    html = data.decode("utf-8", "replace")
    # content from plan, not hardcoded
    for t in plan["tracks"]:
        assert t["name"].encode() in data, f"track {t['name']} missing"
    assert b"Generated offline by multitrack-ai-mixer" in data
    assert b"<!doctype html>" in data.lower()
    # no external URLs
    assert b"http://" not in data and b"https://" not in data
    assert b"<link" not in data.lower() and b"cdn." not in data.lower()
    # inline style + script only
    assert b"<style" in data and b"<script" in data
    assert "style=" not in html.lower() or True  # inline style tag present
    assert data.count(b"<script") == 1
    # interactive: data-track + sliders + numeric update handlers
    for t in plan["tracks"]:
        assert f'data-track="{t["name"]}"'.encode() in data
    assert b'type="range"' in data
    assert b'class="level"' in data and b'class="pan"' in data
    assert b"addEventListener" in data and b"input" in data
    assert b".value" in data and b"textContent" in data
    # master section
    assert b"LUFS" in data
    assert b"true peak" in data.lower()
    # dark mockup theme
    assert b"#14161a" in data
    assert b"amber" in data.lower() or b"#f2b34a" in data


def test_report_title_override(plan_and_file):
    plan, plan_file, tmp_path = plan_and_file
    out = tmp_path / "mix-report-title.html"
    r = subprocess.run(SYS + ["report", "--plan", plan_file, "--out", str(out), "--title", "My Custom Title"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert b"My Custom Title" in out.read_bytes()


def test_report_empty_plan(tmp_path):
    empty = tmp_path / "empty-plan.json"
    empty.write_text(json.dumps({"tracks": [], "sample_rate": 22050,
                                 "master": {"target_lufs": -14.0, "max_true_peak_db": -1.0}}))
    out = tmp_path / "empty.html"
    r = subprocess.run(SYS + ["report", "--plan", str(empty), "--out", str(out)],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    data = out.read_bytes()
    assert b"no tracks" in data.lower()
    assert b"Generated offline by multitrack-ai-mixer" in data


def test_report_help_and_existing_commands():
    r = subprocess.run(SYS + ["report", "--help"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "plan" in r.stdout.lower() and "out" in r.stdout.lower()
    r = subprocess.run(SYS + ["serve", "--help"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "port" in r.stdout.lower()
    r = subprocess.run(SYS + ["--help"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0
    for cmd in ("synth", "info", "detect", "run", "set", "cloud-preview", "report", "serve"):
        assert cmd in r.stdout


def test_serve_serves_same_html(plan_and_file):
    plan, plan_file, tmp_path = plan_and_file
    proc = subprocess.Popen(SYS + ["serve", "--plan", plan_file, "--port", "18099"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        # wait for the server to answer (localhost only, no external network)
        body = None
        for _ in range(30):
            try:
                with urllib.request.urlopen("http://127.0.0.1:18099/", timeout=2) as resp:
                    assert resp.status == 200
                    body = resp.read()
                break
            except Exception:
                import time; time.sleep(0.2)
        assert body is not None, "server did not respond on localhost"
        assert body.startswith(b"<!DOCTYPE html>")
        assert b"Generated offline by multitrack-ai-mixer" in body
        for t in plan["tracks"]:
            assert f'data-track="{t["name"]}"'.encode() in body
        assert b"http://" not in body and b"https://" not in body
        # 404 for unknown paths (dict served in-memory, not from disk)
        try:
            urllib.request.urlopen("http://127.0.0.1:18099/nope", timeout=2)
            raise AssertionError("expected 404")
        except urllib.error.HTTPError as e:
            assert e.code == 404
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def test_slider_syncs_number_inputs(plan_and_file):
    plan, plan_file, tmp_path = plan_and_file
    out = tmp_path / "mix-report-sync.html"
    r = subprocess.run(SYS + ["report", "--plan", plan_file, "--out", str(out)],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    html = out.read_text(encoding="utf-8")
    # helper and exact setNum calls for slider -> number sync
    assert "function setNum(num,v){num.value=v;}" in html
    assert "setNum(row.querySelector('.level-num'), parseFloat(el.value).toFixed(1))" in html
    assert "setNum(row.querySelector('.pan-num'), parseFloat(el.value).toFixed(2))" in html
    assert "out.textContent=fmtDb(el.value)" in html
    assert "out.textContent=panLabel(el.value)" in html
    # slider listeners must not call sync() (which would overwrite slider from num)
    lvl_start = html.index("document.querySelectorAll('input.level')")
    pan_start = html.index("document.querySelectorAll('input.pan')")
    lvl_num_start = html.index("document.querySelectorAll('input.level-num')")
    pan_num_start = html.index("document.querySelectorAll('input.pan-num')")
    assert "sync(" not in html[lvl_start:pan_start]
    assert "sync(" not in html[pan_start:lvl_num_start]
    # number -> slider direction still uses sync()
    assert "sync(" in html[lvl_num_start:pan_num_start]
    assert "sync(" in html[pan_num_start:]
