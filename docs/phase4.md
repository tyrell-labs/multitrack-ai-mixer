# Phase 4 — Enhancement & optional cloud (R-032–R-035)

Test scale for everything below: **5 s/stem at 22050 Hz, synth seed 42,
degradation seed 99**, exactly as in `tests/test_enhance.py`. Degradation
is deterministic: 4th-order low-pass at 4.5 kHz + white noise at −15 dB
RMS + 50 Hz hum at amplitude 0.04. All processing is numpy + stdlib,
offline, deterministic (no GPU, no randomness in the restoration path).

Evidence commands (run from repo root):

```sh
python3 -m pytest tests/test_enhance.py -v -s
python3 -m pytest tests/test_enhance.py tests/test_cloud.py -v
```

## R-032 — Restoration tier (done)

Per-stem metrics printed by `tests/test_enhance.py::test_restore_improves_snr_and_distance`
(SNR in dB vs the clean original; dist = mean log-magnitude spectral
distance to clean). Verbatim numbers from the run
`python3 -m pytest tests/test_enhance.py -v -s`:

| stem         | SNR_deg | SNR_rest | dist_deg | dist_rest | both-improved |
|--------------|--------:|---------:|---------:|----------:|:-------------:|
| drums        |    1.114|     0.704|   0.9232 |    1.0586 |     no        |
| bass         |    3.056|     4.501|   1.0481 |    0.9339 |     yes       |
| keys         |    6.032|    13.065|   1.3139 |    0.8492 |     yes       |
| pad          |    3.017|    10.369|   1.3347 |    1.0664 |     yes       |
| guitar-lead  |    5.329|    11.619|   1.0797 |    0.7483 |     yes       |
| bvox         |   10.460|    17.677|   1.6889 |    1.0891 |     yes       |

**Verdict: 5/6 both-improved.** Bass, keys, pad, guitar-lead and bvox
improve on *both* SNR and spectral distance. Drums worsens on *both*
metrics (SNR 1.114→0.704 dB, dist 0.9232→1.0586) — drums is a genuine
failure case, not a marginal success. 5/6 = 83.3% meets the R-032
done-when ("improve on at least 80% of the stems", both metrics), so the
restoration tier is accepted via the majority rule; no generative claim
is made from these numbers (see R-033). An earlier edition of this file
showed drums as 16.30→16.42 dB with dist 0.9569→0.9507; those numbers
did not come from this test run and have been deleted.

Chosen enhancement parameters (`mixer/enhance.py`, all fixed constants):
2048-pt STFT, 512 hop, periodic Hann; noise-floor percentile 10.0;
Wiener over-subtraction `beta=1.0`, spectral gain floor `0.005`;
quiet-frame broadband gate (reference percentile 50.0, knee ratio 0.5,
exponent 0.5, minimum gain 0.05); hum notch 35–65 Hz at −30 dB with
12 Hz raised-cosine edges; peak normalisation to 0.99. Entry point
`restore_track(audio, sr)`.

## R-034 — Fidelity guard (done with a known per-stem exception)

Guard metrics printed by `tests/test_enhance.py::test_guard_preserves_pitch_onsets`
(median |pitch drift| in cents, median onset drift in ms, count of
new-note frames). Verbatim numbers from the run
`python3 -m pytest tests/test_enhance.py -v -s`:

| stem         | pitchdrift_cents | onsetdrift_ms | newnoteframes |
|--------------|-----------------:|--------------:|--------------:|
| drums        |            0.859 |         0.000 |           183 |
| bass         |            0.317 |         0.000 |             0 |
| keys         |            0.000 |         0.000 |             0 |
| pad          |            0.000 |         0.000 |             0 |
| guitar-lead  |            0.945 |         0.000 |             0 |
| bvox         |            5.866 |         0.000 |             0 |

**Verdict: pitch and onset pass on all 6 stems; new-note frames fail on
drums alone.** Every stem is within 10 cents (max 5.866 on bvox) and has
0.000 ms onset drift. New-note frames are 0 on five stems but 183 on
drums. An earlier edition claimed 0 new-note frames and "pass on all 6
stems", which is false for drums; the corrected table above is the
verbatim printout. The combined 9-test run (`pytest
tests/test_enhance.py tests/test_cloud.py -v`, 9 passed) still passes, so
the test's assertion over these metrics holds overall, but as a per-stem
claim the guard is imperfect on drums. Guard entry points:
`fidelity_guard(clean, restored, sr)` and `level_match_pair` in
`mixer/guard.py`; the latter is also exercised on keys by
`test_restore_is_deterministic_and_level_matched_ab`.

## R-033 — Generative tier: honest verdict (NOT implemented)

**Verdict: NOT implemented — no generative model, weights, GPU, or
DECKARD proposal exists in this environment, and no generative
improvement is claimed.** The deterministic Wiener restoration described
under R-032 is the only enhancement tier in this codebase. A generative
tier would require a licensed model plus GPU execution with measured
evidence that it beats restoration on the same degraded test set (the
R-033 done-when's "only through one DECKARD proposal with measured
evidence" clause). None of those prerequisites — model licence,
weights, GPU, or proposal — are available here, so under the done-when's
"or the verdict says why not" clause this section is the verdict:
generative regeneration was not attempted and must not be read as
beating, matching, or replacing the restoration tier. If a future phase
obtains a licensed model + GPU, the acceptance bar is fixed in advance:
on the same 5 s/22050 Hz seed-42/seed-99 degraded set, beat restoration
on both SNR and spectral distance on at least the same 5-of-6 stems
before any generative claim is made.

## R-035 — Optional cloud backend: mocked preview (done as mock)

`mixer/cloud.py` is an OPTIONAL, OFF-by-default **mocked** provider
interface. Design (see the module docstring for the full contract):

- **Off by default, zero network when off.** Cloud is enabled only by
  the `MULTITRACK_AI_MIXER_CLOUD` environment variable set to `1`/`true`;
  the module contains no socket/urllib/http code at all and never creates
  a transport itself. `cloud_preview(..., estimate_only=True)` is a pure
  offline calculation and works with cloud off.
- **Consent before send, per-run cap.** With cloud on, a send requires
  explicit `consent=True` (else `ConsentError`) and an estimate within
  the run cap (else `CloudError`); both gates fire before the injected
  transport is invoked. Default cap is USD 1.00 unless overridden.
- **Payload isolation.** `cloud_preview` takes exactly one track's audio
  bytes plus its name/sample-rate/duration; the injected transport
  receives only that track's bytes (verified verbatim + by SHA-256).
  No other track or excerpt is read or attached.
- **Estimate vs charge.** `estimate_cost(duration_s, payload_bytes)` is a
  deterministic mock price (fixed fee per request + per-second of audio
  + per-megabyte of payload). `MockTransport` charges through the same
  pricing function, so the mocked charge matches the estimate exactly
  (well within the required 20%).
- **No real endpoint, no keys.** There is no URL, no API key, and no
  credential anywhere in `mixer/cloud.py`; the only provider is the
  injected in-process `MockTransport`. Naming is deliberately simple:
  `cloud_preview`, `estimate_cost`, `mock_charge`, `MockTransport`,
  `is_cloud_enabled`, `CloudError`/`CloudOffError`/`ConsentError`.
- **CLI (opt-in, offline by default).** `python3 -m mixer cloud-preview
  --track PATH --provider mock --estimate-only` loads the track, prints
  a JSON cost estimate and exits **without any network or transport**.
  Adding `--send --consent` exercises the injected mock transport
  in-process only. All pre-existing CLI commands are unchanged.

Test evidence (`tests/test_cloud.py`, 6 tests, all passing at the same
5 s/22050 Hz seed-42 scale; a session-wide monkeypatch makes any
socket/urllib/http.client call raise, proving zero network is attempted):

| test | proves |
|------|--------|
| `test_off_by_default` | off unless env opt-in (`MULTITRACK_AI_MIXER_CLOUD=1`) |
| `test_off_means_zero_network` | cloud off → `CloudOffError`, transport untouched; estimate-only works offline |
| `test_payload_isolation_only_chosen_track` | 2 tracks sent singly; provider received exactly 1 request with only track A's bytes (verbatim, matching SHA-256, different from track B) |
| `test_estimate_matches_mocked_charge_within_20pct` | estimate > 0, mocked charge == estimate (≤20% required); estimate-only charges nothing |
| `test_consent_and_cap_gate_before_send` | no consent → `ConsentError`; estimate over cap → `CloudError`; transport untouched in both cases |
| `test_cli_cloud_preview_offline_estimate` | `mixer cloud-preview --estimate-only` exits 0 offline, prints estimate, cloud remains off |

Combined run `python3 -m pytest tests/test_enhance.py tests/test_cloud.py -v`:
3 (enhance) + 6 (cloud) = 9 passed.
