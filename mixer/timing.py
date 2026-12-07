"""Tiny offline timing + cloud-estimate helper (R-031).

Stdlib-only, no network or HTTP of any kind: cloud cost comes from
the pure formula in :mod:`mixer.cloud`, never from a network call.  The
cloud backend is off by default (see :data:`mixer.cloud.ENABLED_ENV_VAR`).
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass

try:
    import resource  # POSIX only; absent on Windows/e.g. some sandboxes
except ImportError:  # pragma: no cover - platform dependent
    resource = None  # type: ignore[assignment]


def _peak_rss_mb() -> float | None:
    """Peak RSS of this process in MiB, or None where unavailable."""
    if resource is None:
        return None
    try:
        # ru_maxrss is KiB on Linux, bytes on macOS.
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except (ValueError, OSError, AttributeError):  # pragma: no cover
        return None
    if value <= 0:
        return None
    return float(value) / (1024 * 1024) if value < 1024 * 1024 else float(value) / 1024


@dataclass(frozen=True)
class Timing:
    """Result of timing one callable."""

    seconds: float
    peak_rss_mb: float | None = None

    @property
    def realtime_factor(self) -> float:
        """Audio seconds processed per wall second (inf-ish when ~0s)."""
        return float("inf") if self.seconds <= 0 else 1.0 / self.seconds

    def to_dict(self) -> dict:
        return {
            "seconds": self.seconds,
            "peak_rss_mb": self.peak_rss_mb,
            "realtime_factor": self.realtime_factor,
        }


def time_call(fn, *args, **kwargs) -> Timing:
    """Run ``fn(*args, **kwargs)``; return wall seconds + peak RSS."""
    start = time.perf_counter()
    fn(*args, **kwargs)
    return Timing(seconds=max(time.perf_counter() - start, 0.0),
                  peak_rss_mb=_peak_rss_mb())


@contextmanager
def timed():
    """Context manager yielding a mutable record with ``.seconds`` set on exit."""
    record = Timing(seconds=0.0)
    # dataclass is frozen: accumulate via a dict captured in the generator.
    box: dict = {}
    start = time.perf_counter()
    try:
        yield box
    finally:
        box["seconds"] = max(time.perf_counter() - start, 0.0)
        box["peak_rss_mb"] = _peak_rss_mb()
        box["record"] = Timing(seconds=box["seconds"], peak_rss_mb=box["peak_rss_mb"])
    _ = record  # documented shape; live record lives in box["record"]


# --- Cloud estimate passthrough (offline pure functions only) -------------

def cloud_estimate(duration_s: float, payload_bytes: int = 0) -> float:
    """USD estimate for one (hypothetical) cloud run; $0 when cloud off."""
    from mixer import cloud

    if not cloud.is_cloud_enabled():
        return 0.0
    return float(cloud.estimate_cost(duration_s, payload_bytes))


def show_estimate(duration_s: float, payload_bytes: int = 0) -> dict:
    """Human-readable offline estimate summary (mirrors mixer.cloud)."""
    from mixer import cloud

    enabled = bool(cloud.is_cloud_enabled())
    estimate = float(cloud.estimate_cost(duration_s, payload_bytes)) if enabled else 0.0
    return {
        "cloud_enabled": enabled,
        "estimate_usd": estimate,
        "mock_charge_usd": estimate,  # mock matches estimate exactly (R-035)
        "duration_s": float(max(0.0, duration_s)),
        "payload_bytes": int(max(0, payload_bytes)),
        "offline": True,
    }
