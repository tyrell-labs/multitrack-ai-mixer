"""Tiny-fixture tests for tools/manifest_gate.py (R-045 / R-010).

Covers the "agents sign" decision (user, 2026-12-07): a valid named-agent
sign-off at reviewer.agent_signoff is accepted INSTEAD OF human sign-off,
but only for CC0-1.0 / CC-BY-4.0. No real manifest, no real files: the
gate is imported and validate() is called on small in-memory items.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "manifest_gate", ROOT / "tools" / "manifest_gate.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

AGENT_ARTIC = "https://commons.wikimedia.org/wiki/File:Scott_Buckley_-_Pathfinder.oga"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
MIT_URL = "https://opensource.org/licenses/MIT"


def _item(licence_id="CC-BY-4.0", licence_url=CC_BY, **over):
    it = {
        "id": "t1",
        "author": "A U Thor",
        "title": "T",
        "licence_id": licence_id,
        "licence_url": licence_url,
        "item_url": AGENT_ARTIC,
        "evidence_url": AGENT_ARTIC,
        "intended_use": "test",
        "sha256": "a" * 64,
        "licence_text": "CC BY 4.0 (synthetic test fixture)",
        "reviewer": {"reviewer": "agent: test", "date": "2026-12-07",
                     "evidence": ["tests/test_manifest_gate.py"]},
        "evidence_reviewed": False,
        "distribution": "include",
    }
    it.update(over)
    return it


def _valid_signoff():
    return {"agent": "LICENCE-FIRST", "date": "2026-12-07",
            "decision": "accept",
            "what_checked": "opened evidence_url, checked licence_id",
            "evidence": ["docs/real-music/licence-first.md"]}


def test_agent_signoff_ccby_accepted():
    it = _item()
    it["reviewer"]["agent_signoff"] = _valid_signoff()
    assert gate.validate([it]) == []


def test_neither_signoff_rejected():
    it = _item()  # evidence_reviewed=False, no agent_signoff
    errors = gate.validate([it])
    assert errors and any("evidence_reviewed" in e for e in errors)


def test_non_allowlist_licence_rejected_even_with_agent_signoff():
    it = _item(licence_id="MIT", licence_url=MIT_URL)
    it["reviewer"]["agent_signoff"] = _valid_signoff()
    errors = gate.validate([it])
    # MIT is also not in the gate allowlist, so it is rejected overall.
    assert errors and any("licence_id" in e for e in errors)


def test_cc0_agent_signoff_accepted():
    it = _item(licence_id="CC0-1.0", licence_url=CC0)
    it["reviewer"]["agent_signoff"] = _valid_signoff()
    assert gate.validate([it]) == []


def test_invalid_agent_signoff_shape_rejected():
    it = _item()
    so = _valid_signoff()
    so["evidence"] = []  # empty evidence list -> invalid
    it["reviewer"]["agent_signoff"] = so
    errors = gate.validate([it])
    assert errors and any("evidence_reviewed" in e for e in errors)
