# R-045 verification fix — shipped listening-pack `after-master.wav`

## What was wrong

`release/listening-pack/after-master.wav` was the OLD ungated render, not
the BS.1770 gated render. Per `docs/verification/r045-verify.md` it
measured -11.61 LUFS / -2.06 dBTP, failing R-045's -14 LUFS ±1 target
(true peak passed). The passing gated render already existed at
`docs/real-music/listening-pack/after-master-gated-bs1770.wav`.

## Fix (exact copy command, no re-render)

```sh
cp docs/real-music/listening-pack/after-master-gated-bs1770.wav release/listening-pack/after-master.wav
```

No file was re-rendered; `release/listening-pack/before-input.wav` was
left unchanged.

## Before / after measured numbers

Measured with `docs/real-music/measure.py <file> --json` (the script
takes one file at a time; 48 kHz stereo, 60.696 s):

| File | Integrated LUFS | True peak (dBTP) | LUFS ok (-14 ±1) | dBTP ok (≤ -1) |
|---|---|---|---|---|
| `release/listening-pack/after-master.wav` BEFORE (old ungated) | -11.61 | -2.06 | no | yes |
| `release/listening-pack/after-master.wav` AFTER (gated copy) | -14.0 | -2.07 | yes | yes |
| `release/listening-pack/before-input.wav` (unchanged) | -15.34 | -1.18 | no (input, not required to hit target) | yes |

## Hashes (hashlib.sha256, recomputed from disk)

| File | Size (bytes) | sha256 |
|---|---|---|
| `release/listening-pack/after-master.wav` BEFORE | 11653676 | `906ed023bb125d54679bcf04406ae460ff91c4ff2d57057a1332eca01cacdebf` |
| `release/listening-pack/after-master.wav` AFTER | 11653676 | `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f` |
| `release/listening-pack/before-input.wav` (unchanged) | 11653710 | `a15b26b3671c49c56beeedff2943baaaeecda5e62bdf1e9e8eac8b151f38f093` |
| `docs/real-music/listening-pack/after-master-gated-bs1770.wav` (copy source) | 11653676 | `ad4a0f5de1100d01831233e2f42906a33ac45c2c0b9df2fdb2f158ff6688ee9f` |

The AFTER hash matches the gated source hash exactly, confirming a
byte-for-byte copy. The release pointer table in
`release/real-music-listening/README.md` was updated to point at
`release/listening-pack/` with these sizes and hashes.
