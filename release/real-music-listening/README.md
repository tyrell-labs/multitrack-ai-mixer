# R-045 clause (c) — real-music listening pack (release pointer)

The before/after WAV files for the R-045 real-music run ship in
`release/listening-pack/`. Sizes and hashes below were recomputed from
disk with `hashlib.sha256` and `docs/real-music/measure.py` (one file at
a time, `--json`).

| File (in `release/listening-pack/`) | Size (bytes) | sha256 |
|---|---|---|
| `before-input.wav` | 11653710 | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` |
| `after-master.wav` | 11653676 | `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f` |

`after-master.wav` is the BS.1770 gated render matching the -14 LUFS target.

The other variants (the old ungated `after-master.wav`, `after-master-target-m16.wav`, and `after-master-gated-bs1770.wav`, the source of the release copy above) remain in `docs/real-music/listening-pack/` for provenance; see `docs/real-music/real-music-verification-fix.md` for the correction of the shipped `after-master.wav` from the old ungated render (-11.61 LUFS) to the gated render (-14.0 LUFS).

## How to verify

```sh
ls -l release/listening-pack/
sha256sum release/listening-pack/*.wav   # compare against the table above
python3 docs/real-music/measure.py release/listening-pack/after-master.wav --json
python3 docs/real-music/measure.py release/listening-pack/before-input.wav --json
```

Measured (BS.1770 gated, 48 kHz stereo, 60.696 s): `after-master.wav`
-14.0 LUFS / -2.07 dBTP; `before-input.wav` -15.34 LUFS / -1.18 dBTP.

**R-045 still needs human sign-off.** `human_signoff` in `data/manifest.json`
is `MISSING` (human-only; not changed by this fix). This README fix does not claim R-045 verified.
