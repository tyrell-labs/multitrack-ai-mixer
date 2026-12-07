"""test_cloud.py — mocked cloud backend (R-035).

Scale: 5 s/stem at 22050 Hz; clean stems from ``mixer.synth`` seed 42,
the same session as ``tests/test_enhance.py``. Fully offline: a
monkeypatch that raises on ANY socket or ``urllib``/``http.client``
call is installed for the whole test session, so the run proves zero
network is attempted; the only "cloud" is the injected in-process
``MockTransport`` from ``mixer.cloud``. No real endpoint, no API keys.

Covers R-035 done-when conditions:
  (a) off by default -> zero network (socket/urllib raise, nothing trips);
  (b) cloud on -> provider receives ONLY the chosen track's bytes;
  (c) estimate vs mocked charge within 20%;
  plus consent-required and the per-run cost cap.
"""
import hashlib
import socket
import urllib.request
import http.client
from pathlib import Path

import numpy as np
import pytest

import mixer.cloud as cloud
from mixer.loader import load_stem
from mixer.synth import generate_session

SR = 22050
DURATION = 5.0
SEED = 42


def _forbid_network(monkeypatch):
    """Make ANY network attempt fail loudly; a passing test proves none happened."""
    def _raise(*args, **kwargs):
        raise AssertionError("network attempted while cloud test forbids it")
    monkeypatch.setattr(socket, "create_connection", _raise)
    monkeypatch.setattr(socket.socket, "connect", _raise)
    monkeypatch.setattr(urllib.request, "urlopen", _raise)
    monkeypatch.setattr(http.client.HTTPConnection, "request", _raise)
    monkeypatch.setattr(http.client.HTTPSConnection, "request", _raise)


def _to_bytes(stem):
    """Track audio -> raw bytes the cloud payload carries (float32 mono)."""
    audio = np.ascontiguousarray(stem.audio, dtype=np.float32)
    if audio.ndim == 2:
        audio = audio[:, 0]
    return audio.tobytes()


def _two_tracks(tmp_path):
    """Two distinct (audio_bytes, name) pairs from the seed-42 session."""
    session = generate_session(SEED, tmp_path, sr=SR, duration=DURATION)
    entries = session["stems"]
    if isinstance(entries, dict):
        entries = list(entries.values())
    out = []
    for entry in entries[:2]:
        p = Path(entry["path"])
        if not p.is_absolute():
            p = Path(tmp_path) / p
        stem = load_stem(p)
        out.append((_to_bytes(stem), p.name, float(stem.duration), int(stem.sample_rate)))
    assert len(out) == 2
    assert out[0][0] != out[1][0], "the two seed-42 stems must differ"
    return out


def test_off_by_default():
    assert cloud.is_cloud_enabled() is False
    assert cloud.is_cloud_enabled({cloud.ENABLED_ENV_VAR: "1"}) is True
    assert cloud.is_cloud_enabled({cloud.ENABLED_ENV_VAR: "off"}) is False


def test_off_means_zero_network(monkeypatch, tmp_path):
    _forbid_network(monkeypatch)
    (bytes_a, name_a, dur_a, sr_a), _b = _two_tracks(tmp_path)
    transport = cloud.MockTransport()
    # Cloud OFF (default env): must raise before any transport is invoked.
    with pytest.raises(cloud.CloudOffError):
        cloud.cloud_preview(bytes_a, name=name_a, sample_rate=sr_a, duration_s=dur_a,
                            consent=True, transport=transport)
    assert transport.calls == []             # nothing received, nothing sent
    # Estimate-only is a pure offline calculation even with cloud off.
    est = cloud.cloud_preview(bytes_a, name=name_a, sample_rate=sr_a,
                              duration_s=dur_a, estimate_only=True)
    assert est["sent"] is False and transport.calls == []


def test_payload_isolation_only_chosen_track(monkeypatch, tmp_path):
    _forbid_network(monkeypatch)             # mock transport is in-process only
    (bytes_a, name_a, dur_a, sr_a), (bytes_b, _nb, _db, _sb) = _two_tracks(tmp_path)
    transport = cloud.MockTransport()
    result = cloud.cloud_preview(
        bytes_a, name=name_a, sample_rate=sr_a, duration_s=dur_a,
        consent=True, transport=transport, cap=10.0,
        env={cloud.ENABLED_ENV_VAR: "1"},
    )
    assert result["sent"] is True
    assert len(transport.calls) == 1         # exactly one request reached the provider
    seen = transport.calls[0]
    assert seen["name"] == name_a
    assert seen["audio_bytes"] == bytes_a    # only track A's bytes, verbatim
    assert seen["sha256"] == hashlib.sha256(bytes_a).hexdigest()
    assert seen["audio_bytes"] != bytes_b    # track B never sent
    assert len(seen["audio_bytes"]) == len(bytes_a)


def test_estimate_matches_mocked_charge_within_20pct(monkeypatch, tmp_path):
    _forbid_network(monkeypatch)
    (bytes_a, name_a, dur_a, sr_a), _b = _two_tracks(tmp_path)
    estimate = cloud.estimate_cost(dur_a, len(bytes_a))
    assert estimate > 0.0
    result = cloud.cloud_preview(
        bytes_a, name=name_a, sample_rate=sr_a, duration_s=dur_a,
        consent=True, transport=cloud.MockTransport(), cap=10.0,
        env={cloud.ENABLED_ENV_VAR: "1"},
    )
    assert result["sent"] is True
    assert result["estimate"] == pytest.approx(estimate)
    assert abs(result["charge"] - estimate) <= 0.20 * estimate
    # Estimate-only mode never charges and never sends.
    blocked = cloud.cloud_preview(
        bytes_a, name=name_a, sample_rate=sr_a, duration_s=dur_a,
        transport=cloud.MockTransport(), estimate_only=True,
    )
    assert blocked["sent"] is False and blocked["charge"] is None
    assert blocked["estimate"] == pytest.approx(estimate)


def test_consent_and_cap_gate_before_send(tmp_path):
    (bytes_a, name_a, dur_a, sr_a), _b = _two_tracks(tmp_path)
    transport = cloud.MockTransport()
    env = {cloud.ENABLED_ENV_VAR: "1"}
    with pytest.raises(cloud.ConsentError):
        cloud.cloud_preview(bytes_a, name=name_a, sample_rate=sr_a,
                            duration_s=dur_a, consent=False,
                            transport=transport, cap=10.0, env=env)
    assert transport.calls == []
    with pytest.raises(cloud.CloudError):
        cloud.cloud_preview(bytes_a, name=name_a, sample_rate=sr_a,
                            duration_s=dur_a, consent=True,
                            transport=transport, cap=1e-9, env=env)
    assert transport.calls == []


def test_cli_preview_offline_estimate_only(tmp_path, monkeypatch):
    _forbid_network(monkeypatch)
    (bytes_a, name_a, dur_a, sr_a), _b = _two_tracks(tmp_path)
    import sys
    from mixer.__main__ import main
    target = tmp_path / "preview.wav"
    # Reuse the seed-42 stem file the payload came from (bytes may be
    # re-encoded by the loader, but the CLI must not touch the network).
    session_files = sorted(tmp_path.glob("*.wav"))
    assert session_files, "expected seed-42 stem wavs in tmp dir"
    target = session_files[0]
    argv = ["mixer", "cloud-preview", "--track", str(target),
            "--provider", "mock", "--estimate-only"]
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0
    assert cloud.is_cloud_enabled() is False
