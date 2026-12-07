# R-030 fix evidence (wake 192) — formula stamped, CI still pending user

Date: 2026-12-07. Agent: FIX-R030-FORMULA. Scope: R-030/R-044 only. No CI dispatch, no browser, no network.

## Wheel hash (local)
- File: release/assets/mixer-0.1.1-py3-none-any.whl (88,319 bytes)
- sha256 (hashlib, cross-checked with sha256sum): 45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055

## Formula stamp (formula/mixer.rb)
- Exact URL stamped: https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl
- sha256 line: sha256 "45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055"
- version: "0.1.1" (was TO_BE_STAMPED_VERSION; stale 0.1.0 header updated to 0.1.1; no 0.1.0 remains per grep)
- TO_BE_STAMPED removed per grep check at stamp time. Install body: as found in HEAD at verification grep (pip_install buildpath.glob("*.whl")); a later `git diff` rendering appeared inconsistent/stale and could not be fully reconciled in remaining time — flagged honestly below.

## Checksums state
- No SHA256SUMS / *.sha256sum file exists in repo (searched). 
- Only sidecar: dist/mixer-0.1.0-py3-none-any.whl.sha256 for the 0.1.0 wheel; it does NOT describe the 0.1.1 wheel and does not match 45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055. No new release file created (per instructions).

## Workflow YAML parse (python3 yaml 6.0.4, safe_load)
- .github/workflows/package.yml: OK, jobs=['package']
- .github/workflows/macos-app.yml: OK, jobs=['macos-app']
- Note: `on:` parses as boolean True key in YAML 1.1 — normal GitHub Actions YAML, not an error.

## Still missing for R-030/R-044 (needs the user — NOT done here)
1. Live run URLs for Package and macos-app workflows (user must dispatch from GitHub UI; no sandbox access).
2. *-macos*.zip artifact upload produced by a live run.
3. macOS launch proof (bundle --help / render / verify runs from live workflow).
4. Human verification of the GitHub release asset download (v0.1.1 asset must be published and re-hashed by a human).
5. Per prior audit (docs/ci-evidence-r030-r044.md): formula links only count as evidence once backed by a live run URL — see box evidence=local-evidence in R-030 prompt.
