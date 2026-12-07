# macOS app zip — staging note (R-044)

Staged the already-built macOS app zip into the release assets.

- Source run: green `macos-app` run 47796727593
- Source artifact: `.tyrell/ci/MultitrackAIMixer-macos.zip`
- Destined asset: `release/assets/mixer-0.1.1-macos.zip`
- Size: 91455 bytes
- SHA-256: 624d24f7e94f27d1a85d7c62fb795515e4cdfeecad94ca52503f9c55ec3c9fae
- .app path inside: `MultitrackAIMixer.app`

Verified by listing the zip contents (29 entries, top-level `MultitrackAIMixer.app/`).
Copied as a binary; the zip was not unzipped into the repo.
