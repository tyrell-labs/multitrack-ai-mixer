#!/usr/bin/env python3
"""Offline manifest gate (R-010) -- Python stdlib only, no network.

Validates data/manifest.json as a whole, then (only if valid) generates
deterministic LICENSES.md and ATTRIBUTION.md.

Inspection remains manual: this gate checks fields, licence consistency
and policy only; a human must open evidence_url and confirm the licence
actually applies to that item before setting evidence_reviewed=true.

User decision 2026-12-07 ("agents sign"): a named agent's sign-off may be
accepted instead of human sign-off, but ONLY for CC0-1.0 / CC-BY-4.0
licences. Such a sign-off lives at reviewer.agent_signoff and must be an
object with: a non-empty ``agent`` string, a ``date`` in YYYY-MM-DD form,
a non-empty ``decision``, a non-empty ``what_checked`` and a non-empty
``evidence`` list. It counts as the inspection sign-off only when the item
licence is in that subset of the allowlist; for any other licence, or when
neither evidence_reviewed nor a valid agent sign-off is present, the item
is rejected.

Per-item contract (all required):
  id               stable unique ID, [A-Za-z0-9._-]
  item_url         exact https URL of the item
  evidence_url     exact https URL of the licence/evidence page
  author, title    non-empty strings
  licence_id       allowlisted ID (verified CC0 / CC-BY only, below)
  licence_url      must exactly equal the canonical URL for licence_id
  intended_use     non-empty string
  sha256           64 lowercase hex chars of the item bytes
  evidence_reviewed  must be explicitly true (manual inspection done)
  distribution     "include" or "reference-only"; anything else is rejected

Optional: local_path (path relative to repo root / manifest dir) -- its
bytes are hash-checked only when --check-files is passed.

Usage:
  python3 tools/manifest_gate.py [--manifest data/manifest.json]
      [--licenses-out LICENSES.md] [--attribution-out ATTRIBUTION.md]
      [--check-files] [--validate-only]
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import date as _date
from pathlib import Path
from urllib.parse import urlparse

# Initial allowlist: verified CC0 / CC-BY only. Adding a licence requires
# verifying its canonical URL here; unknown IDs are rejected.
ALLOWLIST = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
}
DISTRIBUTIONS = {"include", "reference-only"}
# Licences for which a named-agent sign-off (reviewer.agent_signoff) may
# stand in for human sign-off, per user decision 2026-12-07 "agents sign".
AGENT_SIGNOFF_LICENCES = {"CC0-1.0", "CC-BY-4.0"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MANUAL_NOTE = (
    "Evidence inspection remains manual: this gate checks fields and "
    "licence consistency only. Acceptance requires human sign-off "
    "(evidence_reviewed=true) OR, per user decision 2026-12-07 "
    "('agents sign'), a valid named-agent sign-off at "
    "reviewer.agent_signoff (agent, YYYY-MM-DD date, decision, "
    "what_checked, non-empty evidence list) and only for "
    "CC0-1.0 / CC-BY-4.0 licences. Any other licence, or neither "
    "sign-off present, is rejected."
)


def _is_https_url(v):
    if not isinstance(v, str) or not v or any(c.isspace() for c in v):
        return False
    try:
        p = urlparse(v)
    except ValueError:
        return False
    return p.scheme == "https" and bool(p.netloc)


def _nonempty(v):
    return isinstance(v, str) and bool(v.strip())


_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _valid_agent_signoff(reviewer):
    """True iff reviewer['agent_signoff'] is a valid named-agent sign-off.

    Valid means: an object with a non-empty agent string, a date in
    YYYY-MM-DD form (real calendar date), a non-empty decision, a
    non-empty what_checked and a non-empty evidence list.
    """
    if not isinstance(reviewer, dict):
        return False
    so = reviewer.get("agent_signoff")
    if not isinstance(so, dict):
        return False
    if not _nonempty(so.get("agent")):
        return False
    date = so.get("date")
    if not (isinstance(date, str) and _DATE_RE.match(date)):
        return False
    try:
        year, month, day = (int(part) for part in date.split("-"))
        _date(year, month, day)
    except (ValueError, TypeError):
        return False
    if not _nonempty(so.get("decision")) or not _nonempty(so.get("what_checked")):
        return False
    ev = so.get("evidence")
    if not (isinstance(ev, list) and ev
            and all(_nonempty(e) for e in ev)):
        return False
    return True


def validate(items):
    """Return list of error strings; empty means valid. Checks everything."""
    errors = []
    if not isinstance(items, list):
        return ["manifest: 'items' must be a list"]
    seen = {}
    for i, it in enumerate(items):
        where = f"items[{i}]"
        if not isinstance(it, dict):
            errors.append(f"{where}: must be an object")
            continue
        iid = it.get("id")
        if isinstance(iid, str) and iid:
            where = f"items[{i}] (id={iid})"
            if iid in seen:
                errors.append(f"{where}: duplicate id (first at items[{seen[iid]}])")
            else:
                seen[iid] = i
        # Absent / malformed fields
        if not (isinstance(iid, str) and ID_RE.match(iid)):
            errors.append(f"{where}: id absent/malformed (stable unique ID required)")
        for f in ("author", "title", "intended_use"):
            if not _nonempty(it.get(f)):
                errors.append(f"{where}: {f} absent/malformed (non-empty string required)")
        for f in ("item_url", "evidence_url"):
            if not _is_https_url(it.get(f)):
                errors.append(f"{where}: {f} absent/malformed (exact https URL required)")
        # Licence: unknown/unverified, or URL inconsistent with licence ID
        lic = it.get("licence_id")
        if lic not in ALLOWLIST:
            errors.append(f"{where}: licence_id unknown/unverified: {lic!r} "
                          f"(allowlist: {sorted(ALLOWLIST)})")
        elif it.get("licence_url") != ALLOWLIST[lic]:
            errors.append(f"{where}: licence_url inconsistent with licence_id "
                          f"{lic}: expected {ALLOWLIST[lic]!r}, got {it.get('licence_url')!r}")
        # sha256
        sha = it.get("sha256")
        if not (isinstance(sha, str) and SHA_RE.match(sha)):
            errors.append(f"{where}: sha256 absent/malformed (64 lowercase hex required)")
        # Inspection sign-off: human sign-off (evidence_reviewed=True)
        # OR a valid named-agent sign-off, but the agent route is only
        # accepted for CC0-1.0 / CC-BY-4.0 (user decision 2026-12-07).
        # Any other licence, or neither sign-off present, is rejected.
        _human = it.get("evidence_reviewed") is True
        _agent = (lic in AGENT_SIGNOFF_LICENCES
                  and _valid_agent_signoff(it.get("reviewer")))
        if not (_human or _agent):
            errors.append(f"{where}: evidence_reviewed must be explicitly true "
                          f"or a valid reviewer.agent_signoff for a "
                          f"CC0-1.0/CC-BY-4.0 item must be present "
                          f"({MANUAL_NOTE})")
        # Distribution outside policy
        if it.get("distribution") not in DISTRIBUTIONS:
            errors.append(f"{where}: distribution outside policy: "
                          f"{it.get('distribution')!r} (allowed: {sorted(DISTRIBUTIONS)})")
    return errors


def check_files(items, base):
    """Hash-check local_path files against recorded sha256."""
    errors = []
    for it in items:
        rel = it.get("local_path")
        if rel is None:
            continue
        if not isinstance(rel, str) or not rel:
            errors.append(f"id={it.get('id')}: local_path malformed")
            continue
        p = (base / rel).resolve()
        if not p.is_file():
            errors.append(f"id={it.get('id')}: local_path not found: {rel}")
            continue
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest != it.get("sha256"):
            errors.append(f"id={it.get('id')}: sha256 mismatch for {rel}: "
                          f"file {digest} != recorded {it.get('sha256')}")
    return errors


def render_licenses(items):
    lines = [
        "# Licences",
        "",
        "Generated by `tools/manifest_gate.py` from `data/manifest.json`. "
        "Do not edit by hand; regenerate.",
        "",
        MANUAL_NOTE,
        "",
        "Allowlist (verified CC0/CC-BY only): " +
        ", ".join(f"{k} ({v})" for k, v in sorted(ALLOWLIST.items())) + ".",
        "",
    ]
    if not items:
        lines.append("No items admitted.")
    else:
        lines += ["| ID | Title | Licence | Licence URL | Distribution | "
                  "Intended use | SHA-256 | Item URL | Evidence URL |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for it in items:  # items pre-sorted by id for determinism
            cells = [it["id"], it["title"], it["licence_id"], it["licence_url"],
                     it["distribution"], it["intended_use"], it["sha256"],
                     it["item_url"], it["evidence_url"]]
            lines.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return "\n".join(lines) + "\n"


def render_attribution(items):
    lines = [
        "# Attribution",
        "",
        "Generated by `tools/manifest_gate.py` from `data/manifest.json`. "
        "Do not edit by hand; regenerate.",
        "",
        MANUAL_NOTE,
        "",
    ]
    if not items:
        lines.append("No items admitted.")
    else:
        for it in items:
            lines.append(f"- {it['author']}, \"{it['title']}\" ({it['id']}), "
                         f"licence {it['licence_id']} ({it['licence_url']}), "
                         f"item: {it['item_url']}, evidence: {it['evidence_url']}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate manifest; generate licence docs.")
    ap.add_argument("--manifest", default="data/manifest.json")
    ap.add_argument("--licenses-out", default="LICENSES.md")
    ap.add_argument("--attribution-out", default="ATTRIBUTION.md")
    ap.add_argument("--check-files", action="store_true",
                    help="also verify sha256 of any local_path files")
    ap.add_argument("--validate-only", action="store_true",
                    help="validate only; do not write docs")
    a = ap.parse_args(argv)
    mpath = Path(a.manifest)
    try:
        raw = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception as e:  # malformed JSON / missing file
        print(f"error: cannot load manifest {mpath}: {e}", file=sys.stderr)
        return 1
    if isinstance(raw, dict):
        items = raw.get("items")
    else:
        items = raw
    errors = validate(items)
    if not errors and a.check_files:
        errors = check_files(items, mpath.parent.parent if mpath.parent.name == "data" else mpath.parent)
    if errors:
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        print(f"error: manifest invalid ({len(errors)} error(s)); docs not generated",
              file=sys.stderr)
        return 1
    items = sorted(items, key=lambda it: it["id"])  # deterministic output
    if not a.validate_only:
        Path(a.licenses_out).write_text(render_licenses(items), encoding="utf-8")
        Path(a.attribution_out).write_text(render_attribution(items), encoding="utf-8")
    print(f"ok: {len(items)} item(s) valid; {MANUAL_NOTE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
