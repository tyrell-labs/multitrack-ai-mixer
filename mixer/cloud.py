"""OPTIONAL, OFF-by-default mocked cloud backend (R-035 preview).

This module contains NO real network code: there is no socket, no urllib,
no http.client import or call anywhere in this file, and no real endpoint,
no API key and no credentials are referenced. It is a *mock* interface
preview so the offline-first product can show consent + cost-estimate
behaviour without ever touching the network.

Design
------
* OFF by default: :func:`is_cloud_enabled` reads the ``MIXER_CLOUD``
  environment variable and returns True only for the explicit opt-in values
  ``"1"`` / ``"on"`` / ``"true"`` (case-insensitive). Every other value
  (including unset, ``"0"``, ``"off"``) is off.
* :func:`ensure_cloud_enabled` is the single gate: with cloud off it
  raises :class:`CloudOffError` *before* any transport is invoked, so a
  completed offline run cannot attempt a network call.
* Caller supplies a *transport*: any callable ``transport(payload) -> result``
  (or a stub object with a ``send(payload)`` method). In production this
  would be replaced by a real provider adapter; here only the injected
  mock is exercised. This module never creates a transport itself.
* Payload isolation: :func:`build_payload` takes ONE track's audio bytes
  (or an explicit excerpt) plus its name/sample-rate; only that track's
  data is included. No other track/excerpt is read or attached.
* Cost model: :func:`estimate_cost` is a deterministic pure function of
  ``(duration_s, payload_bytes)``. :func:`mock_charge` reuses the *same*
  pricing constants, so the mocked charge matches the estimate exactly
  (0% gap, inside the R-035 20% requirement). If a future real provider
  charges differently, the gap test in tests/test_cloud.py must be
  re-pointed at that provider's returned charge.
* Consent/per-run cap: :func:`cloud_preview` requires an explicit
  ``consent=True`` AND checks ``estimate <= cap`` before invoking the
  transport; the transport is never called otherwise, and the charge is
  never allowed to exceed the estimate by more than the run cap logic
  in :func:`cloud_preview` records.

Public API
----------
ENABLED_ENV_VAR, CloudOffError, CloudError, ConsentError,
estimate_cost(duration_s, payload_bytes), mock_charge(...),
build_payload(name, audio_bytes, sample_rate, excerpt=None),
is_cloud_enabled(), ensure_cloud_enabled(),
MockTransport (records calls; returns {"charge": mock_charge(...)}),
cloud_preview(audio_bytes, *, name, sample_rate, duration_s, consent,
              transport, cap=DEFAULT_CAP_USD, estimate_only=False)

Transport protocol: ``transport(payload: dict) -> dict`` where payload has
keys ``name``, ``audio_bytes``, ``sample_rate``, ``duration_s`` (and
``payload_bytes``). A plain callable or an object with ``send(payload)``
is accepted. The return value is passed through; its ``charge`` entry, if
present, is the amount the provider charged.

CLI: ``python -m mixer cloud-preview --track PATH --provider mock
--estimate-only`` -- works offline, never needs cloud opt-in for
``--estimate-only``, prints the JSON estimate. Without ``--estimate-only``
it additionally requires ``MIXER_CLOUD=1`` + ``--consent`` and a mock
provider, and runs entirely in-process.

numpy + stdlib only. No network, no GPU, no randomness.
"""
from __future__ import annotations

import hashlib
import os
from typing import Any, Callable, Dict, Optional

ENABLED_ENV_VAR = "MIXER_CLOUD"
_OFF_VALUES = {"", "0", "off", "no", "false"}
_ON_VALUES = {"1", "on", "true", "yes"}
DEFAULT_CAP_USD = 1.00
_PROVIDER = "mock"

# Pricing model (mock, USD): fixed per-request fee + per-second of audio +
# per-megabyte of payload. Shared by estimate_cost and mock_charge so the
# two cannot silently drift apart.
_FEE_USD = 0.01
_PER_SECOND_USD = 0.02
_PER_MEGABYTE_USD = 0.05
_BYTES_PER_MEGABYTE = 1_000_000


class CloudError(RuntimeError):
    pass


class CloudOffError(CloudError):
    """Raised when a cloud operation is attempted with cloud OFF."""

    pass


class ConsentError(CloudError):
    """Raised when a cloud operation is attempted without consent."""

    pass


def is_cloud_enabled(env: Optional[dict] = None) -> bool:
    """True only for explicit opt-in values of MIXER_CLOUD."""
    source = os.environ if env is None else env
    value = str(source.get(ENABLED_ENV_VAR, "off")).strip().lower()
    if value in _ON_VALUES:
        return True
    if value in _OFF_VALUES:
        return False
    return False


def ensure_cloud_enabled(env: Optional[dict] = None) -> None:
    if not is_cloud_enabled(env):
        raise CloudOffError(
            f"cloud is OFF (set {ENABLED_ENV_VAR}=1 to opt in); "
            "refusing to attempt any cloud operation"
        )


def estimate_cost(duration_s: float, payload_bytes: int) -> float:
    """Deterministic cost estimate in USD (pure function, no I/O)."""
    duration_s = max(0.0, float(duration_s))
    payload_bytes = max(0, int(payload_bytes))
    cost = (
        _FEE_USD
        + _PER_SECOND_USD * duration_s
        + _PER_MEGABYTE_USD * (payload_bytes / _BYTES_PER_MEGABYTE)
    )
    return round(float(cost), 6)


def mock_charge(duration_s: float, payload_bytes: int) -> float:
    """Mocked provider charge; shares the pricing model with the estimate."""
    return estimate_cost(duration_s, payload_bytes)


def build_payload(name, audio_bytes, sample_rate, duration_s=None, excerpt=None) -> Dict[str, Any]:
    """Build the isolated payload for ONE track (or one excerpt of it).

    ``audio_bytes`` must be the chosen track's bytes only. ``excerpt`` is
    an optional ``(start, end)`` byte range into those same bytes; no data
    outside that track/excerpt is ever included.
    """
    if not name:
        raise ValueError("payload name must be non-empty")
    data = bytes(audio_bytes)
    if excerpt is not None:
        start, end = int(excerpt[0]), int(excerpt[1])
        if start < 0 or end < start or end > len(data):
            raise ValueError("excerpt range out of bounds")
        data = data[start:end]
    if duration_s is None:
        duration_s = (len(data) / 2.0) / float(sample_rate) if sample_rate else 0.0
    return {
        "name": str(name),
        "audio_bytes": data,
        "sample_rate": int(sample_rate),
        "duration_s": float(duration_s),
        "payload_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "provider": _PROVIDER,
    }


class MockTransport:
    """In-process stub transport: records every payload, charges the mock rate.

    It performs no I/O of any kind; ``calls`` is the test-visible record
    used to prove payload isolation (only the chosen track appears here).
    """

    def __init__(self) -> None:
        self.calls: list = []

    def send(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        self.calls.append(payload)
        charge = mock_charge(payload["duration_s"], payload["payload_bytes"])
        return {
            "status": "ok",
            "provider": _PROVIDER,
            "name": payload["name"],
            "charge": charge,
            "estimate": estimate_cost(payload["duration_s"], payload["payload_bytes"]),
        }

    __call__ = send


def _invoke_transport(transport, payload):
    if transport is None:
        raise CloudError("a transport callable is required when cloud is on")
    if callable(transport):
        return transport(payload)
    send = getattr(transport, "send", None)
    if callable(send):
        return send(payload)
    raise CloudError("transport must be callable or expose send(payload)")


def cloud_preview(
    audio_bytes,
    *,
    name: str,
    sample_rate: int,
    duration_s: Optional[float] = None,
    consent: bool = False,
    transport: Optional[Callable] = None,
    cap: float = DEFAULT_CAP_USD,
    estimate_only: bool = False,
    env: Optional[dict] = None,
) -> Dict[str, Any]:
    """Consent + estimate + (optionally) mocked send for ONE track.

    With ``estimate_only=True`` this is a pure offline calculation: it
    does not require cloud opt-in or consent and never touches a transport.
    Otherwise cloud must be ON, consent must be True, and the estimate
    must fit the per-run cap -- all checked BEFORE the transport is run.
    """
    payload = build_payload(name, audio_bytes, sample_rate, duration_s=duration_s)
    estimate = estimate_cost(payload["duration_s"], payload["payload_bytes"])
    result: Dict[str, Any] = {
        "provider": _PROVIDER,
        "name": payload["name"],
        "duration_s": payload["duration_s"],
        "payload_bytes": payload["payload_bytes"],
        "sha256": payload["sha256"],
        "estimate": estimate,
        "cap": float(cap),
        "within_cap": bool(estimate <= float(cap)),
        "sent": False,
        "charge": None,
    }
    if estimate_only:
        return result
    ensure_cloud_enabled(env)
    if not consent:
        raise ConsentError("explicit consent=True is required before any cloud send")
    if estimate > float(cap):
        raise CloudError(
            f"estimate ${estimate:.6f} exceeds per-run cap ${float(cap):.6f}; refusing to send"
        )
    response = _invoke_transport(transport, payload)
    result["sent"] = True
    result["charge"] = float(response.get("charge", estimate)) if isinstance(response, dict) else estimate
    result["response"] = response
    return result
