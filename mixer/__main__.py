"""CLI: python -m mixer synth|info|detect. Spec: contract §7, §8."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .loader import LoaderError, load_stem
from .synth import generate_session
from .detect import detect_instrument
from .descriptors import reference_descriptors


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mixer", description="Phase-1 analysis core")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("synth", help="generate a labelled session")
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--out", required=True)
    s.add_argument("--sr", type=int, default=22050)
    s.add_argument("--duration", type=float, default=8.0)

    i = sub.add_parser("info", help="loader + descriptors for PATH")
    i.add_argument("path")

    d = sub.add_parser("detect", help="detect_instrument for PATH")
    d.add_argument("path")

    args = p.parse_args(argv)
    try:
        if args.cmd == "synth":
            manifest = generate_session(args.seed, args.out, sr=args.sr, duration=args.duration)
            print(json.dumps(manifest, sort_keys=True, indent=2))
            return 0
        if args.cmd == "info":
            stem = load_stem(args.path)
            desc = reference_descriptors(stem)
            print(json.dumps({
                "path": stem.source_path,
                "sample_rate": stem.sample_rate,
                "channels": stem.channels,
                "duration": stem.duration,
                "descriptors": desc,
            }, sort_keys=True, indent=2))
            return 0
        if args.cmd == "detect":
            label, conf = detect_instrument(Path(args.path))
            print(json.dumps({"path": str(args.path), "label": label, "confidence": round(conf, 6)},
                             sort_keys=True, indent=2))
            return 0
    except (LoaderError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
