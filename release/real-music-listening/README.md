# R-045 clause (c) — real-music listening pack (release pointer)

The before/after WAV files for the R-045 real-music run are **not copied into
`release/`**: the pack is ~46 MB (4 WAVs of ~12 MB each), above the >10 MB
small-files-only copy threshold. The real files live in
`docs/real-music/listening-pack/` (committed to git). This README is the
release-side pointer required by R-045 clause (c).

## Files (exact paths, sha256 recomputed 2026-12-07 — see `docs/real-music/verification-f.md`)

| File | Size (bytes) | SHA-256 |
|---|---|---|
| `docs/real-music/listening-pack/before-input.wav` | 11653710 | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` |
| `docs/real-music/listening-pack/after-master.wav` | 11653676 | `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf` |
| `docs/real-music/listening-pack/after-master-gated-bs1770.wav` | 11653676 | `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f` |
| `docs/real-music/listening-pack/after-master-target-m16.wav` | 11653676 | `f95ebb5481e27050351442cb3d20fb140d3b4a6915f96719de9e20674af6d27a` |

Corrections vs the earlier version of this table (see `docs/real-music/verification-f.md`):

- `before-input.wav`: earlier hash was wrong; the 64-char hash above was
  recomputed from disk with `hashlib.sha256`.
- `after-master.wav`: earlier hash was 61 chars (malformed); the 64-char hash
  above was recomputed from disk.
- `after-master-target-noclip.wav`: **row dropped**. The file is absent from
  `docs/real-music/listening-pack/` and no documented command in
  `docs/real-music/real-music-report.md` produces it, so it was not regenerated.
- `before-master-ungated.wav`: **not listed, because it was removed from the
  pack**. It was byte-identical to `after-master.wav` (same sha256), so it was
  not distinct "before" evidence. See `docs/real-music/verification-f.md` for
  the withdrawal of the −11.61 LUFS "before" claim.

## How to fetch

```sh
git clone <repo> && ls -l docs/real-music/listening-pack/
sha256sum docs/real-music/listening-pack/*.wav   # compare against the table above
```

No download, re-render, or re-measure was done for this release entry: these
are the same before/after files measured by `docs/real-music/verification.md`
(clause b) and described in `docs/real-music/real-music-report.md`.

**R-045 still needs human sign-off.** `human_signoff` in `data/manifest.json`
is `MISSING` (human-only; not changed by this fix). This README fix does not
claim R-045 verified.
