"""Tiny-fixture, mocked-network tests for data/acquire.py (R-011).

No real network, no real datasets. urlopen is monkeypatched with a fake
response object. All fixtures are a few dozen bytes in tmp_path.
"""
import hashlib
import importlib.util
import json
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("acquire", ROOT / "data" / "acquire.py")
acquire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acquire)

PAYLOAD = b"tiny-fixture-audio-bytes-0123456789"
SHA = hashlib.sha256(PAYLOAD).hexdigest()


def make_item(**over):
    it = {
        "id": "test-item-01",
        "author": "Fixture Author",
        "title": "Fixture Tone",
        "intended_use": "test",
        "distribution": "include",
        "licence_id": "CC0-1.0",
        "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "item_url": "https://example.invalid/fixture.wav",
        "evidence_url": "https://example.invalid/evidence",
        "evidence_reviewed": True,
        "sha256": SHA,
    }
    it.update(over)
    return it


class Headers(dict):
    def get(self, k, d=None):  # case-insensitive enough for our fakes
        for kk, vv in self.items():
            if kk.lower() == k.lower():
                return vv
        return d


class FakeResp:
    def __init__(self, body, status=200, headers=None):
        self._body = body
        self.status = status
        self.headers = Headers(headers or {})
        self._pos = 0
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def read(self, n=-1):
        if self._pos >= len(self._body):
            return b""
        if n is None or n < 0:
            n = len(self._body) - self._pos
        chunk = self._body[self._pos:self._pos + n]
        self._pos += len(chunk)
        return chunk


class FakeOpener:
    """Counts calls; honours Range like a real server (206 + remainder)."""
    def __init__(self, body=PAYLOAD, headers=None):
        self.body = body
        self.headers = headers
        self.calls = []
    def __call__(self, req, timeout=None):
        self.calls.append(req)
        rng = None
        for k, v in req.header_items():
            if k.lower() == "range":
                rng = v
        hdrs = dict(self.headers or {})
        if rng and rng.startswith("bytes=") and rng.endswith("-"):
            start = int(rng[6:-1])
            hdrs.setdefault("Content-Length", str(len(self.body) - start))
            return FakeResp(self.body[start:], status=206, headers=hdrs)
        hdrs.setdefault("Content-Length", str(len(self.body)))
        return FakeResp(self.body, status=200, headers=hdrs)


def run_main(tmp_path, items, monkeypatch, opener, **extra):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"version": 1, "policy": "test", "items": items}))
    cache = tmp_path / "cache"
    monkeypatch.setattr(urllib.request, "urlopen", opener)
    args = ["--manifest", str(manifest), "--cache-dir", str(cache),
            "--delay", "0", "--retries", "1", "--timeout", "5"]
    for k, v in extra.items():
        args += [f"--{k.replace('_', '-')}", str(v)]
    rc = acquire.main(args)
    return rc, cache


# (a) fail-closed validation: no fetch attempted for any bad item
@pytest.mark.parametrize("over", [
    {"licence_id": "CC-BY-NC-4.0",
     "licence_url": "https://creativecommons.org/licenses/by-nc/4.0/"},
    {"licence_id": "MIT", "licence_url": "https://example.invalid/mit"},
    {"evidence_reviewed": False},
    {"evidence_reviewed": None},
    {"item_url": "http://example.invalid/fixture.wav"},
    {"evidence_url": "http://example.invalid/evidence"},
    {"sha256": "not-hex"},
    {"sha256": ""},
    {"sha256": None},
    {"sha256": "A" * 64},  # uppercase: must be lowercase hex
    {"id": "BAD ID!"},
    {"author": ""},
])
def test_a_fail_closed_no_fetch(tmp_path, monkeypatch, over):
    opener = FakeOpener()
    rc, cache = run_main(tmp_path, [make_item(**over)], monkeypatch, opener)
    assert rc == 1
    assert opener.calls == [], "urlopen must not be attempted for refused items"
    assert not cache.exists() or not any(cache.iterdir())


def test_a_missing_evidence_reviewed_key_no_fetch(tmp_path, monkeypatch):
    it = make_item()
    del it["evidence_reviewed"]
    opener = FakeOpener()
    rc, cache = run_main(tmp_path, [it], monkeypatch, opener)
    assert rc == 1 and opener.calls == []


def test_a_validate_item_direct():
    assert acquire.validate_item(make_item()) == []
    assert acquire.validate_item(make_item(licence_id="CC-BY-NC-4.0")) != []
    assert acquire.validate_item(make_item(item_url="http://x/y")) != []


# happy path (baseline for b/c/d)
def test_happy_path_fetch(tmp_path, monkeypatch):
    opener = FakeOpener()
    rc, cache = run_main(tmp_path, [make_item()], monkeypatch, opener)
    assert rc == 0 and len(opener.calls) == 1
    dest = next(cache.glob("test-item-01-*.wav"))
    assert dest.read_bytes() == PAYLOAD
    sidecar = json.loads((cache / (dest.name + ".json")).read_text())
    assert sidecar["sha256"] == SHA and sidecar["size_bytes"] == len(PAYLOAD)


# (b) size-cap abort: Content-Length over cap AND mid-stream over cap
def test_b_size_cap_content_length(tmp_path, monkeypatch):
    opener = FakeOpener(headers={"Content-Length": str(10 ** 6)})
    rc, cache = run_main(tmp_path, [make_item()], monkeypatch, opener,
                         max_bytes_per_file=16)
    assert rc == 1
    assert not list(cache.glob("test-item-01-*.wav"))  # no dest
    assert not list(cache.glob("*.part")), "partial must be removed"


def test_b_size_cap_mid_stream_no_content_length(tmp_path, monkeypatch):
    class NoCL(FakeOpener):
        def __call__(self, req, timeout=None):
            self.calls.append(req)
            return FakeResp(self.body, status=200, headers={})  # no Content-Length
    opener = NoCL()
    rc, cache = run_main(tmp_path, [make_item()], monkeypatch, opener,
                         max_bytes_per_file=16)
    assert rc == 1
    assert not list(cache.glob("test-item-01-*.wav"))
    assert not list(cache.glob("*.part"))


# (c) SHA256 mismatch rejected, nothing kept
def test_c_sha_mismatch_rejected(tmp_path, monkeypatch):
    wrong = hashlib.sha256(b"different bytes").hexdigest()
    opener = FakeOpener()
    rc, cache = run_main(tmp_path, [make_item(sha256=wrong)], monkeypatch, opener)
    assert rc == 1 and len(opener.calls) == 1
    assert not list(cache.glob("test-item-01-*.wav"))
    assert not list(cache.glob("*.part"))


# (d) resume / skip-if-verified: second run performs no re-download
def test_d_skip_if_verified_no_redownload(tmp_path, monkeypatch):
    opener = FakeOpener()
    rc, _ = run_main(tmp_path, [make_item()], monkeypatch, opener)
    assert rc == 0 and len(opener.calls) == 1
    rc, _ = run_main(tmp_path, [make_item()], monkeypatch, opener)
    assert rc == 0
    assert len(opener.calls) == 1, "verified file must be skipped, no re-download"


def test_d_resume_from_part(tmp_path, monkeypatch):
    # Simulate an interrupted download: .part holds first half, server 206s rest.
    cache = tmp_path / "cache"
    cache.mkdir()
    half = PAYLOAD[:10]
    (cache / "test-item-01-fixture.wav.part").write_bytes(half)
    opener = FakeOpener()
    rc, cache2 = run_main(tmp_path, [make_item()], monkeypatch, opener)
    assert rc == 0
    dest = next(cache2.glob("test-item-01-*.wav"))
    assert dest.read_bytes() == PAYLOAD
    ranges = [dict(req.header_items()).get("Range") for req in opener.calls]
    assert ranges and ranges[0] == f"bytes={len(half)}-", f"Range header sent: {ranges}"
