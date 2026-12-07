"""Tests for R-031: timing helper, offline cloud estimate, measure --help."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_timing_positive_for_sleep_and_noop():
    from mixer.timing import time_call

    t = time_call(time.sleep, 0.02)
    assert t.seconds >= 0.02
    assert t.seconds > 0
    assert t.realtime_factor > 0
    noop = time_call(lambda: None)
    assert noop.seconds >= 0
    assert noop.to_dict()["seconds"] == noop.seconds


def test_timing_context_manager():
    from mixer.timing import timed

    with timed() as box:
        time.sleep(0.01)
    assert box["seconds"] >= 0.01
    assert box["record"].seconds == box["seconds"]


def test_cloud_estimate_offline_nonnegative(monkeypatch):
    from mixer.timing import cloud_estimate, show_estimate

    monkeypatch.setenv("CALDER_CLOUD", "0")
    from mixer import cloud
    monkeypatch.setattr(cloud, "is_cloud_enabled", lambda: False)
    est = cloud_estimate(10.0, 1_000_000)
    assert est == 0.0  # cloud off => $0 charged
    d = show_estimate(10.0, 1_000_000)
    assert d["estimate_usd"] == 0.0
    assert d["offline"] is True
    assert d["cloud_enabled"] is False  # formula not charged while off


def test_cloud_estimate_enabled_matches_formula(monkeypatch):
    from mixer import cloud
    from mixer.timing import cloud_estimate

    monkeypatch.setattr(cloud, "is_cloud_enabled", lambda: True)
    est = cloud_estimate(10.0, 1_000_000)
    assert est == cloud.estimate_cost(10.0, 1_000_000)
    assert est >= 0


def test_timing_module_has_no_network_imports():
    text = (ROOT / "mixer" / "timing.py").read_text()
    for banned in ("requests", "urllib", "socket", "http.client"):
        assert banned not in text


def test_measure_help_exits_zero_without_long_run():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "measure.py"),
                        "--help"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0
    assert "measure" in (r.stdout + r.stderr).lower() or "--out" in r.stdout
