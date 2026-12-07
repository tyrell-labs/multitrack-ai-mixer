#!/usr/bin/env python3
"""Stamp formula/mixer.rb with version, download url and sha256.

Usage:
    python3 scripts/stamp_formula.py --version 0.1.0 \
        --url https://example.com/mixer-0.1.0-py3-none-any.whl \
        --sha256 <64-hex-chars>
    # or, from a JSON object with version/url/sha256 keys:
    python3 scripts/stamp_formula.py release.json

Only stdlib is used. The formula keeps TO_BE_STAMPED_* tokens until this
script runs; the script replaces them in place. Run
`ruby -c formula/mixer.rb` afterwards if ruby is available.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FORMULA = Path("formula/mixer.rb")
TOKENS = {
    "version": "TO_BE_STAMPED_VERSION",
    "url": "TO_BE_STAMPED_URL",
    "sha256": "TO_BE_STAMPED_SHA256",
}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _stamp(text: str, values: dict[str, str]) -> str:
    for key, token in TOKENS.items():
        value = values.get(key, "")
        if not value:
            continue
        if token not in text:
            raise ValueError(f"token {token!r} not found in {FORMULA}")
        text = text.replace(token, value)
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json_file", nargs="?", help="JSON file with version/url/sha256")
    parser.add_argument("--from-json", dest="from_json", help="path to JSON file with version/url/sha256")
    parser.add_argument("--formula", default=str(FORMULA), help="formula file to stamp (default: formula/mixer.rb)")
    parser.add_argument("--version")
    parser.add_argument("--url")
    parser.add_argument("--sha256")
    parser.add_argument("--check", action="store_true", help="verify only, write nothing")
    args = parser.parse_args(argv)

    values: dict[str, str] = {}
    json_path = args.from_json or args.json_file
    if json_path:
        try:
            values = json.loads(Path(json_path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            parser.exit(2, f"error: cannot read JSON from {json_path}: {exc}\n")
    else:
        values = {"version": args.version or "", "url": args.url or "",
                  "sha256": args.sha256 or ""}

    missing = [key for key in ("version", "url", "sha256") if not values.get(key)]
    if missing:
        parser.exit(2, f"error: missing required value(s): {', '.join(missing)}\n")
    if not SHA256_RE.match(str(values["sha256"])):
        parser.exit(2, "error: sha256 must be 64 lowercase hex characters\n")

    try:
        text = Path(args.formula).read_text(encoding="utf-8")
    except OSError as exc:
        parser.exit(2, f"error: cannot read {args.formula}: {exc}\n")

    try:
        stamped = _stamp(text, values)
    except ValueError as exc:
        parser.exit(2, f"error: {exc}\n")

    leftover = [t for t in TOKENS.values() if t in stamped]
    if leftover:
        parser.exit(2, f"error: tokens left unstamped: {', '.join(leftover)}\n")

    if args.check:
        print(f"check OK: {args.formula} would be stamped with version {values['version']}")
        return 0

    Path(args.formula).write_text(stamped, encoding="utf-8")
    print(f"stamped {args.formula}: version={values['version']} sha256={values['sha256'][:12]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
