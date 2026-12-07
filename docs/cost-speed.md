# Cost and speed (R-031)

Measured by `scripts/measure.py` (run it again to refresh). Offline,
deterministic synthetic session; no network, cloud off by default.

Test scale: 10s @ 22050Hz, 3 stems
(drums/bass/keys), seed 7, on `Linux-7.0.0-44-generic-x86_64-with-glibc2.39`.

## Measured run

| run | stems | duration (s) | wall (s) | realtime factor (x) | peak RSS |
|---|---|---|---|---|---|
| `mixer run` (offline) | 3 | 10.0 | 1.070 | 9.35 | 0.1 MiB |

Realtime factor = audio seconds / wall seconds (>=1 means faster than
realtime; lower is slower). Outputs written for this run: master.wav, mix-plan.json, mix-plan.md, mix.wav
(3 tracks in `mix-plan.json`).

## Cost

- Offline (default): **$0** — nothing is uploaded; `mixer run` is local.
- Cloud estimate (pure formula in `mixer/cloud.py`, no network):
  fee + $0.02/s + $0.05/MB. For this 10s payload the
  `estimate_cost` formula (duration+bytes) gives
  $0.0000 *if* cloud were enabled. Cloud is off
  by default, so the charged amount in this run is $0.
- User-measured cloud charge (fill in after an opt-in cloud run): _n/a — not measured_.

| run | cloud charged (USD) | cloud estimate (USD) | note |
|---|---|---|---|
| offline (this file) | 0.00 | 0.0000 (0.00 while cloud off) | formula only, no upload |
| opt-in cloud | _user to fill_ | see `mixer cloud-preview --help` | enable per README/spec |

See [`docs/cost-speed.md`](cost-speed.md) generation: `python scripts/measure.py`.
