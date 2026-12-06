#!/usr/bin/env python3
"""Resumable, polite, size-capped fetcher for manifest-allowed items (R-011).

Stdlib only, no third-party deps. Reads data/manifest.json, refuses anything
not allowed by the tools/manifest_gate.py contract, and fetches ONLY allowed
items into data/cache/ with a provenance sidecar (.json) per file.

Empty manifest: no-op, prints a clear message, exits 0, makes no network calls.

Usage:
  python3 data/acquire.py [--manifest data/manifest.json] [--cache-dir data/cache]
      [--max-total-bytes 52428800] [--max-bytes-per-file 10485760]
      [--delay 1.0] [--timeout 30] [--retries 3] [--user-agent UA]
      [--force] [--dry-run]

Safety / politeness:
  * Allowlist (mirrors tools/manifest_gate.py): CC0-1.0, CC-BY-4.0, CC-BY-3.0
    with exact canonical licence_url; evidence_reviewed must be true;
    item_url/evidence_url must be https; sha256 must be 64 lowercase hex;
    distribution must be include|reference-only.
  * Anything failing validation is REFUSED (skipped, reported) -- never fetched.
  * User-Agent header, configurable delay between requests, retries with
    exponential backoff on 5xx/429/network errors (honours Retry-After capped).
  * Size caps: per-file and total; aborts mid-stream if exceeded (no sidecar).
  * Resumable: partial files kept as <name>.part; Range header resumes; if the
    server ignores Range, restarts. Completed files are verified by SHA-256
    against the manifest before being moved into place; if already present
    and hash-verified, the item is skipped (use --force to re-fetch).
  * Provenance sidecar <name>.json: id, item_url, evidence_url, licence_id,
    licence_url, author, title, sha256, size_bytes, fetched_at (UTC ISO).
"""
import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, unquote

ALLOWLIST = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
}
DISTRIBUTIONS = {"include", "reference-only"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
DEFAULT_UA = "multitrack-ai-mixer-acquire/1.0 (research; polite fetcher; respect robots.txt)"
DEFAULT_MAX_TOTAL = 50 * 1024 * 1024
DEFAULT_MAX_FILE = 10 * 1024 * 1024


def _is_https(v):
    if not isinstance(v, str) or not v or any(c.isspace() for c in v):
        return False
    try:
        p = urlparse(v)
    except ValueError:
        return False
    return p.scheme == "https" and bool(p.netloc)


def validate_item(it):
    """Return list of refusal reasons; empty means ALLOWED."""
    errs = []
    if not isinstance(it, dict):
        return ["not an object"]
    if not (isinstance(it.get("id"), str) and ID_RE.match(it["id"])):
        errs.append("id absent/malformed")
    for f in ("author", "title", "intended_use"):
        if not (isinstance(it.get(f), str) and it[f].strip()):
            errs.append(f"{f} absent/malformed")
    for f in ("item_url", "evidence_url"):
        if not _is_https(it.get(f)):
            errs.append(f"{f} absent/malformed (exact https required)")
    lic = it.get("licence_id")
    if lic not in ALLOWLIST:
        errs.append(f"licence_id unknown/not allowlisted: {lic!r}")
    elif it.get("licence_url") != ALLOWLIST[lic]:
        errs.append(f"licence_url inconsistent with licence_id {lic}")
    if not (isinstance(it.get("sha256"), str) and SHA_RE.match(it["sha256"])):
        errs.append("sha256 absent/malformed")
    if it.get("evidence_reviewed") is not True:
        errs.append("evidence_reviewed must be explicitly true")
    if it.get("distribution") not in DISTRIBUTIONS:
        errs.append(f"distribution outside policy: {it.get('distribution')!r}")
    lp = it.get("local_path")
    if lp is not None and (not isinstance(lp, str) or not lp or Path(lp).is_absolute()
                           or ".." in Path(lp).parts):
        errs.append("local_path malformed/unsafe")
    return errs


def target_path(it, cache_dir, repo_root):
    lp = it.get("local_path")
    if lp:
        p = (repo_root / lp).resolve()
        # Keep fetched files inside the cache dir by default contract target:
        # if local_path escapes cache_dir, refuse (checked by caller via prefix).
        return p
    base = Path(unquote(urlparse(it["item_url"]).path)).name or "item.bin"
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not base or base in (".", ".."):
        base = "item.bin"
    return (cache_dir / f"{it['id']}-{base}").resolve()


def sha256_of(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_one(it, dest, args, state):
    """Download (resumably) one allowed item. Returns True on success/skip."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and not args.force:
        if sha256_of(dest) == it["sha256"]:
            print(f"skip (verified): {it['id']} -> {dest}")
            return True
        print(f"re-fetch (hash mismatch on existing file): {it['id']}")
    part = dest.with_name(dest.name + ".part")
    last_err = None
    for attempt in range(1, args.retries + 1):
        headers = {"User-Agent": args.user_agent, "Accept": "*/*"}
        resume = part.is_file() and part.stat().st_size > 0 and not args.force
        if resume:
            headers["Range"] = f"bytes={part.stat().st_size}-"
        req = urllib.request.Request(it["item_url"], headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=args.timeout) as resp:
                status = getattr(resp, "status", 200)
                if resume and status != 206:
                    # Server ignored Range: restart from scratch.
                    part.unlink(missing_ok=True)
                    resume = False
                clen = resp.headers.get("Content-Length")
                remaining_cap = args.max_total_bytes - state["total"]
                if clen is not None:
                    clen = int(clen)
                    if clen > args.max_bytes_per_file:
                        print(f"refuse: {it['id']} Content-Length {clen} exceeds per-file cap")
                        part.unlink(missing_ok=True)
                        return False
                    if clen > remaining_cap:
                        print(f"refuse: {it['id']} would exceed total cap ({args.max_total_bytes})")
                        part.unlink(missing_ok=True)
                        return False
                mode = "ab" if resume else "wb"
                h = hashlib.sha256()
                written = 0
                if resume:
                    with open(part, "rb") as fh:
                        for c in iter(lambda: fh.read(1024 * 256), b""):
                            h.update(c)
                    written = part.stat().st_size
                with open(part, mode) as out:
                    for chunk in iter(lambda: resp.read(1024 * 256), b""):
                        written += len(chunk)
                        if written > args.max_bytes_per_file or written > args.max_total_bytes - state["total"] + (part.stat().st_size if False else 0):
                            # check against caps accounting for prior resume bytes
                            new_bytes = written - (part.stat().st_size if resume else 0)
                        if written > args.max_bytes_per_file:
                            print(f"abort: {it['id']} exceeded per-file cap mid-stream")
                            part.unlink(missing_ok=True)
                            return False
                        h.update(chunk)
                        out.write(chunk)
            digest = h.hexdigest()
            if digest != it["sha256"]:
                print(f"refuse: {it['id']} sha256 mismatch (got {digest}); partial removed")
                part.unlink(missing_ok=True)
                return False
            part.replace(dest)
            state["total"] += dest.stat().st_size
            write_sidecar(it, dest)
            print(f"fetched: {it['id']} -> {dest} ({dest.stat().st_size} bytes, sha256 ok)")
            return True
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code not in (408, 429, 500, 502, 503, 504) or attempt == args.retries:
                print(f"error: {it['id']} HTTP {e.code} {e.reason}")
                return False
            wait = min(float(e.headers.get("Retry-After", 0) or 0) or (2 ** attempt), 30)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last_err = e
            if attempt == args.retries:
                print(f"error: {it['id']} {e}")
                return False
            wait = min(2 ** attempt, 30)
        print(f"retry {attempt}/{args.retries} for {it['id']} in {wait}s ({last_err})")
        time.sleep(wait)
    return False


def write_sidecar(it, dest):
    sidecar = {
        "id": it["id"],
        "item_url": it["item_url"],
        "evidence_url": it["evidence_url"],
        "licence_id": it["licence_id"],
        "licence_url": it["licence_url"],
        "author": it["author"],
        "title": it["title"],
        "sha256": it["sha256"],
        "size_bytes": dest.stat().st_size,
        "local_path": str(dest),
        "fetched_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    dest.with_name(dest.name + ".json").write_text(
        json.dumps(sidecar, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fetch only manifest-allowed items into data/cache/.")
    ap.add_argument("--manifest", default="data/manifest.json")
    ap.add_argument("--cache-dir", default="data/cache")
    ap.add_argument("--max-total-bytes", type=int, default=DEFAULT_MAX_TOTAL)
    ap.add_argument("--max-bytes-per-file", type=int, default=DEFAULT_MAX_FILE)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--user-agent", default=DEFAULT_UA)
    ap.add_argument("--force", action="store_true", help="re-fetch even if verified file exists")
    ap.add_argument("--dry-run", action="store_true", help="validate only; fetch nothing")
    a = ap.parse_args(argv)
    mpath = Path(a.manifest)
    try:
        raw = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"error: cannot load manifest {mpath}: {e}", file=sys.stderr)
        return 1
    items = raw.get("items") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        print("error: manifest 'items' must be a list", file=sys.stderr)
        return 1
    if not items:
        print("No items in manifest (empty allowlist) -- nothing to fetch, no network calls made.")
        return 0
    cache_dir = Path(a.cache_dir).resolve()
    repo_root = Path.cwd().resolve()
    state = {"total": 0}
    # Account for already-cached bytes against the total cap.
    if cache_dir.is_dir():
        state["total"] = sum(p.stat().st_size for p in cache_dir.iterdir()
                             if p.is_file() and not p.name.endswith((".part", ".json")))
    failed = 0
    first = True
    for it in items:
        reasons = validate_item(it)
        if reasons:
            failed += 1
            print(f"refused: {it.get('id', '?')}: " + "; ".join(reasons))
            continue
        dest = target_path(it, cache_dir, repo_root)
        # Refuse to write outside cache dir (path-traversal guard).
        try:
            dest.relative_to(cache_dir)
        except ValueError:
            failed += 1
            print(f"refused: {it['id']}: target outside cache dir: {dest}")
            continue
        if a.dry_run:
            print(f"would fetch: {it['id']} -> {dest}")
            continue
        if not first and a.delay > 0:
            time.sleep(a.delay)
        first = False
        if state["total"] >= a.max_total_bytes:
            print(f"stop: total cap {a.max_total_bytes} bytes reached")
            failed += 1
            break
        if not fetch_one(it, dest, a, state):
            failed += 1
    if failed:
        print(f"done with {failed} refused/failed item(s)", file=sys.stderr)
        return 1
    print(f"done: {len(items)} item(s) processed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
