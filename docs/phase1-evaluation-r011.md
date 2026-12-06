# Phase 1 evaluation — R-011 Data acquisition (offline, mocked fetches only)

- **Requirement:** R-011 — scripts fetch allowed items into `data/cache/`, resumable, polite, size-capped. ([spec #3], see `REQUIREMENTS.md` R-011 "done when").
- **Code read:** `data/acquire.py` (289 lines, stdlib-only), licence gate `tools/manifest_gate.py` (allowlist CC0-1.0 / CC-BY-4.0 / CC-BY-3.0 with exact canonical `licence_url`, `evidence_reviewed: true`, https URLs, 64-hex `sha256`), `data/manifest.json` (empty items — no real fetch), `data/README.md`, existing `tests/test_acquire.py` (20 tests).
- **Network constraint honoured:** NO network download. All fetches mocked. URLs are `https://example.invalid/...`, never resolved. Test scale: 3 manifest items, 35-byte payload, tiny `/tmp` manifests — per instructions. No full-size run (full-size = real download, out of scope/banned by this task); the shipped empty manifest is a no-op by design.

## Method / exact commands run

All commands run from `/work` on 2026 (worktree). Raw logs trimmed only for brevity; exit codes and counts below are verbatim from tool output.

```bash
# 1) code read + politeness grep (no execution of fetcher against network)
grep -n "delay\|sleep\|User-Agent\|USER_AGENT\|backoff\|Retry-After\|time\.sleep" data/acquire.py
grep -n "DEFAULT_MAX\|MAX_BYTES\|max_bytes_per_file" data/acquire.py

# 2) independent evaluator (this evaluation, NOT the shipped test suite)
python3 /tmp/run_r011_eval.py
# Script: /tmp/run_r011_eval.py — imports data/acquire.py via importlib,
# monkeypatches urllib.request.urlopen with FakeOpener/FakeResp in-memory
# (35-byte payload, Content-Length header, Range→206 support),
# builds 3-item manifests in /tmp/r011-eval/{check1,check2,check3,check3b}/manifest.json,
# calls acquire.main(["--manifest",...,"--cache-dir",...,"--delay","0","--retries","1",...]).
# No socket/urlopen-on-real-URL path is reachable: urlopen is replaced before every main() call.

# 3) existing suite (regression, also fully mocked: urlopen monkeypatched in tests/test_acquire.py)
python3 -m pytest tests/test_acquire.py -q
```

### Raw output (independent evaluator, condensed — full JSON kept in git history of this file's run)

```
fetched: r011-valid -> /tmp/r011-eval/check1/cache/r011-valid-fixture.wav (35 bytes, sha256 ok)
refused: r011-nolicence: licence_id unknown/not allowlisted: ''
refused: r011-nc: licence_id unknown/not allowlisted: 'CC-BY-NC-4.0'
done with 2 refused/failed item(s)
refuse: r011-cap Content-Length 35 exceeds per-file cap
done with 1 refused/failed item(s)
fetched: r011-resume -> /tmp/r011-eval/check3/cache/r011-resume-fixture.wav (35 bytes, sha256 ok)
skip (verified): r011-resume -> /tmp/r011-eval/check3/cache/r011-resume-fixture.wav
fetched: r011-part -> /tmp/r011-eval/check3b/cache/r011-part-fixture.wav (35 bytes, sha256 ok)
{"check1": [1, 1, ["https://example.invalid/fixture.wav"], ["r011-valid-fixture.wav","r011-valid-fixture.wav.json"]],
 "check1_validate": [[], ["licence_id unknown/not allowlisted: ''"], ["licence_id unknown/not allowlisted: 'CC-BY-NC-4.0'"]],
 "check2": [1, [], 1],
 "check3": [0, 1, 0, 1, ["r011-resume-fixture.wav","r011-resume-fixture.wav.json"]],
 "check3b": [0, ["bytes=10-"], ["r011-part-fixture.wav","r011-part-fixture.wav.json"]],
 "check4": {"delay_default_1.0": true, "sleep_between": true, "user_agent": true, "backoff_retry_after": true}}
....................  [100%]
20 passed in 0.06s
```

## Results per check

### (1) Items without a recorded licence are rejected — **PASS**

- `validate_item()` directly: valid CC0 item → `[]` (no errors); `licence_id:""` → `["licence_id unknown/not allowlisted: ''"]`; `CC-BY-NC-4.0` → rejected as not allowlisted. The allowlist in `tools/manifest_gate.py` / mirrored in `acquire.py` is CC0-1.0/CC-BY-4.0/CC-BY-3.0 only; NC and blank are refused before any fetch.
- End-to-end (3-item manifest: valid + no-licence + NC): exit 1, exactly **1** mocked fetch (the valid item), 2 items refused with the licence reason, cache contains only the valid file + its `.json` sidecar.
- Note: refusal is per-item (run continues for allowed items, exits 1 at end) rather than whole-run fail-closed. That satisfies "items without a recorded licence are rejected" — the unlicensed item itself is never fetched — and matches the shipped tests' intent. No unlicensed file ever reached the cache.
- Evidence: `refused: r011-nolicence: licence_id unknown/not allowlisted: ''` above.

### (2) A size cap is enforced — **PASS**

- Defaults in code: `DEFAULT_MAX_FILE = 10 MiB` (`--max-bytes-per-file`), `DEFAULT_MAX_TOTAL = 50 MiB` (`--max-total-bytes`) — `data/acquire.py:53-54,224-225`.
- Behaviour: pre-flight `Content-Length` check (`if clen > args.max_bytes_per_file: refuse`, line 147) plus mid-stream abort if `written > cap` (lines 166/169), with no sidecar written.
- Test: 35-byte mocked payload with `--max-bytes-per-file 16` → `refuse: r011-cap Content-Length 35 exceeds per-file cap`, exit 1, cache **empty** (no file, no sidecar), 1 mocked call (the aborted fetch).
- Evidence: `check2: [1, [], 1]` above.

### (3) A second run is resumable (skips already cached files, no re-fetch) — **PASS**

- Completed-file resume: run 1 exit 0, 1 mocked fetch, file + sidecar in cache; run 2 against the same cache → `skip (verified): r011-resume ...`, exit 0, **still 1 total mocked fetch** (0 new calls on run 2). Verified by SHA-256 against the manifest before skipping — a corrupt/changed cache file would be re-fetched, not trusted.
- Partial-file resume (bonus, same check): pre-seeded `r011-part-fixture.wav.part` with 10 bytes → fetcher sent `Range: bytes=10-`, server mock returned 206, final file is the full 35-byte payload, SHA-256 verified, sidecar written. Evidence: `check3b: [0, ["bytes=10-"], [...]]`.

### (4) The request is polite (delay / rate limit present in code) — **PASS**

- Code evidence (all present, `data/acquire.py`): `--delay` argument default **1.0 s** between requests (line 226); `if not first and a.delay > 0: time.sleep(a.delay)` between items (lines 272-273); `User-Agent` header on every request (line 131); exponential backoff with `Retry-After` honoured (capped at 30 s) on 5xx/429/network errors (lines 190-198).
- Evaluator set `--delay 0` only to keep the offline test instant; the shipped default (1.0 s) is what a real run uses. No busy-loop or unbounded retry: `retries` is capped (default 3, evaluator used 1).
- Evidence: `check4: {delay_default_1.0: true, sleep_between: true, user_agent: true, backoff_retry_after: true}` + grep output in the run log.

## Regression

- Shipped suite: `python3 -m pytest tests/test_acquire.py -q` → **20 passed in 0.06s**. Consistent with the four checks above; no failures to report.

## Verdict

**All four checks PASS → R-011 verified** (within the scope of this offline evaluation: mocked fetches, 3 tiny items, `/tmp` manifests; no network was used and none is needed to establish the four behaviours above).

Honest limits:
- No real HTTP fetch was performed (per task rules), so live-server behaviours (real `Range` handling, real `Retry-After`, real `User-Agent` filtering by a host, TLS, redirects) are **not** verified — only the code paths via mocked responses.
- `data/manifest.json` ships empty, so there is no allowed item to fetch in production yet; the first real dataset admission still needs a human to open each `evidence_url` and set `evidence_reviewed: true` (the gate checks fields, not truth of the licence — `tools/manifest_gate.py` docstring).
- Politeness is a fixed 1 s delay + backoff, not adaptive per-host rate limiting; adequate for the stated "polite" requirement, worth revisiting if many hosts are added.

## Files changed by this evaluation

- `docs/phase1-evaluation-r011.md` (this file) — added.
- `/tmp/run_r011_eval.py`, `/tmp/r011-eval/` — temporary, outside the repo, not committed.
- No changes to `data/acquire.py`, `tools/manifest_gate.py`, `data/manifest.json`, or `tests/test_acquire.py`.
