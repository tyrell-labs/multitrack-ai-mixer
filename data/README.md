# Data acquisition (R-011)

- Fetcher: `data/acquire.py` (Python stdlib only, no network deps).
- Allowlist: `data/manifest.json` — the ONLY items ever fetched. The fetcher
  mirrors `tools/manifest_gate.py`: licence must be CC0-1.0 / CC-BY-4.0 /
  CC-BY-3.0 with the exact canonical licence URL, `evidence_reviewed: true`,
  https `item_url`/`evidence_url`, 64-hex `sha256`, distribution
  `include|reference-only`. Anything else is refused and never fetched.
- Empty manifest: `python3 data/acquire.py` is a no-op, prints a clear
  message, exits 0, makes no network calls.

## Cache policy

- Files land in `data/cache/` (gitignored) as `<id>-<basename-of-item_url>`
  (or the manifest `local_path`, if it stays inside the cache dir), plus a
  provenance sidecar `<file>.json` with `url` (item_url), `licence`
  (licence_id/licence_url), `checksum` (sha256), author/title, evidence_url,
  size and fetch timestamp.
- Polite by default: identifying `User-Agent`, 1s delay between requests,
  up to 3 retries with backoff (honours `Retry-After`, capped 30s).
- Size-capped: `--max-bytes-per-file` (default 10MB) and
  `--max-total-bytes` (default 50MB); over-cap downloads abort mid-stream.
- Resumable: partials are kept as `<file>.part` and resumed with a `Range`
  header; completed files are SHA-256-verified against the manifest before
  use and skipped on re-runs. Use `--force` to re-fetch, `--dry-run` to
  validate only.

## How to add an item

1. Find a specific item whose licence page unambiguously states CC0/CC-BY
   (item-level, not just site-level). Record the exact item URL.
2. Download it once manually, compute `sha256sum`, and open the evidence
   page to confirm the licence covers that item.
3. Add an entry to `data/manifest.json` with all gate-required fields
   (`id, item_url, evidence_url, author, title, licence_id, licence_url,
   intended_use, sha256, evidence_reviewed: true, distribution`).
4. Run `python3 tools/manifest_gate.py` (optionally `--check-files`) to
   validate and regenerate `LICENSES.md` / `ATTRIBUTION.md`.
5. Run `python3 data/acquire.py` to fetch it into `data/cache/` with sidecar.

Never add an item with an unknown, NC, ND, SA, or otherwise non-allowlisted
licence — the gate and the fetcher both refuse it.
