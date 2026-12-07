#!/usr/bin/env python3
"""Measure offline cost+speed of `mixer run` at small scale (R-031).

Creates a tiny deterministic synthetic session (3 stems, 10 s @ 22050 Hz
by default, via mixer.synth), times ``mixer.__main__.run_render`` directly
(no subprocess, no network, cloud off), and writes docs/cost-speed.md.

Usage: python scripts/measure.py [--out docs/cost-speed.md] [--seed 7]
       [--duration 10.0] [--sr 22050]
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mixer.synth import generate_session  # noqa: E402
from mixer.__main__ import run_render  # noqa: E402
from mixer.timing import cloud_estimate, timed  # noqa: E402


def measure(seed: int = 7, duration: float = 10.0, sr: int = 22050,
            n_stems: int = 3) -> dict:
    """Run one timed offline render; return a JSON-able result dict."""
    instruments = ["drums", "bass", "keys", "pad"][: max(1, n_stems)]
    with tempfile.TemporaryDirectory(prefix="cost-speed-") as td:
        stem_dir = Path(td) / "stems"
        out_dir = Path(td) / "out"
        generate_session(seed, stem_dir, sr=sr, duration=duration,
                         instruments=instruments)
        stems = sorted(str(p) for p in stem_dir.glob("*.wav"))
        # Stem payload size for the (offline) estimate formula.
        payload_bytes = sum(Path(p).stat().st_size for p in stems)
        with timed() as box:
            run_render(str(stem_dir), str(out_dir), sr=sr)
        plan = json.loads((out_dir / "mix-plan.json").read_text())
        files = sorted(p.name for p in out_dir.iterdir())
        return {
            "seed": seed, "sr": sr, "duration_s": float(duration),
            "n_stems": len(stems),
            "wall_seconds": box["seconds"],
            "peak_rss_mb": box.get("peak_rss_mb"),
            "plan_tracks": len(plan.get("tracks", [])),
            "out_files": files,
            "cloud_estimate_usd": cloud_estimate(duration, payload_bytes),
            "platform": platform.platform(),
        }


def render_markdown(r: dict) -> str:
    rt = r["wall_seconds"] / r["duration_s"] if r["duration_s"] else 0.0
    factor = (r["duration_s"] / r["wall_seconds"]) if r["wall_seconds"] else float("inf")
    rss = f'{r["peak_rss_mb"]:.1f} MiB' if r["peak_rss_mb"] is not None else "n/a"
    return f"""# Cost and speed (R-031)

Measured by `scripts/measure.py` (run it again to refresh). Offline,
deterministic synthetic session; no network, cloud off by default.

Test scale: {r['duration_s']:.0f}s @ {r['sr']}Hz, {r['n_stems']} stems
(drums/bass/keys), seed {r['seed']}, on `{r['platform']}`.

## Measured run

| run | stems | duration (s) | wall (s) | realtime factor (x) | peak RSS |
|---|---|---|---|---|---|
| `mixer run` (offline) | {r['n_stems']} | {r['duration_s']:.1f} | {r['wall_seconds']:.3f} | {factor:.2f} | {rss} |

Realtime factor = audio seconds / wall seconds (>=1 means faster than
realtime; lower is slower). Outputs written for this run: {", ".join(r["out_files"])}
({r["plan_tracks"]} tracks in `mix-plan.json`).

## Cost

- Offline (default): **$0** — nothing is uploaded; `mixer run` is local.
- Cloud estimate (pure formula in `mixer/cloud.py`, no network):
  fee + $0.02/s + $0.05/MB. For this {r["duration_s"]:.0f}s payload the
  `estimate_cost` formula (duration+bytes) gives
  ${r["cloud_estimate_usd"]:.4f} *if* cloud were enabled. Cloud is off
  by default, so the charged amount in this run is $0.
- User-measured cloud charge (fill in after an opt-in cloud run): _n/a — not measured_.

| run | cloud charged (USD) | cloud estimate (USD) | note |
|---|---|---|---|
| offline (this file) | 0.00 | {r["cloud_estimate_usd"]:.4f} (0.00 while cloud off) | formula only, no upload |
| opt-in cloud | _user to fill_ | see `mixer cloud-preview --help` | enable per README/spec |

See [`docs/cost-speed.md`](cost-speed.md) generation: `python scripts/measure.py`.
"""


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description="Measure offline cost/speed (R-031)")
    ap.add_argument("--out", default=str(ROOT / "docs" / "cost-speed.md"))
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--duration", type=float, default=10.0)
    ap.add_argument("--sr", type=int, default=22050)
    ap.add_argument("--stems", type=int, default=3)
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    result = measure(seed=args.seed, duration=args.duration, sr=args.sr,
                     n_stems=args.stems)
    result["measure_elapsed_s"] = time.perf_counter() - t0
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(result))
    print(f"wrote {out} (wall {result['wall_seconds']:.3f}s for "
          f"{result['n_stems']} stems x {result['duration_s']:.0f}s @ {result['sr']}Hz)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
