# R-045 clause (c) — real-music listening pack (release pointer)

The before/after WAV files for the R-045 real-music run are **not copied into
`release/`**: the pack is ~56 MB (5 WAVs of ~12 MB each), above the >10 MB
small-files-only copy threshold. The real files live in
`docs/real-music/listening-pack/` (committed to git). This README is the
release-side pointer required by R-045 clause (c).

## Files (exact paths, sha256 measured 2026-12-07)

| File | Size | SHA-256 |
|---|---|---|
| `docs/real-music/listening-pack/before-input.wav` | 12 MB | `0c3527b89a906c87ba60aa958fc266b7e100869c4bab3a57c29b6f220d59f9d0` |
| `docs/real-music/listening-pack/after-master.wav` | 12 MB | `906ed023bb125d54679bcf04406999088b66cae0be9b24564be3f31bfcc85` |
| `docs/real-music/listening-pack/after-master-gated-bs1770.wav` | 12 MB | `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f` |
| `docs/real-music/listening-pack/after-master-target-m16.wav` | 12 MB | `f95ebb5481e27050351442cb3d20fb140d3b4a6915f96719de9e20674af6d27a` |
| `docs/real-music/listening-pack/after-master-target-noclip.wav` | 12 MB | `e097baade249a70453c7a79dfb6ef8b5b3a930e930a23bb64ec34774d1cc` |

## How to fetch

```sh
git clone <repo> && ls -l docs/real-music/listening-pack/
sha256sum docs/real-music/listening-pack/*.wav   # compare against the table above
```

No download, re-render, or re-measure was done for this release entry: these
are the same before/after files measured by `docs/real-music/verification.md`
(clause b) and described in `docs/real-music/real-music-report.md`.
