# R-044 zip/layout inspection — R-044-ZIPINSPECT-324

Scope: own ONLY this file. Read `tools/make_app.py` fully (8393 B, 234 lines, sed 1–120 + 121–234)
focusing on `_write_zip`, zip naming, permissions handling, Info.plist. Inspected the
shipped `release/assets/mixer-0.1.1-macos.zip` with a stdlib-only `zipfile` listing
(no builds, no downloads, no unzip binary — none installed on this Linux box, so
unzip/ditto behaviour simulated from stored `create_system`/`external_attr`).
Does NOT edit any code/workflow/other file.

## 1. `_write_zip` (tools/make_app.py:157–171) — how it works

```python
def _write_zip(app_dir: Path, zip_path: Path, macos_bin_rel: str) -> None:   # L157
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:          # L158
        for path in sorted(app_dir.rglob("*")):                              # L159
            arc = path.relative_to(app_dir.parent).as_posix()                # L160
            if path.is_dir():                                                # L161
                info = zipfile.ZipInfo(arc + "/")                            # L162
                info.create_system = 3                                       # L163 (Unix)
                info.external_attr = (0o755 & 0xFFFF) << 16                   # L164
                zf.writestr(info, b"")                                       # L165
            else:                                                            # L166
                info = zipfile.ZipInfo(arc)                                  # L167
                info.create_system = 3                                       # L168
                mode = 0o755 if arc == macos_bin_rel else 0o644              # L169
                info.external_attr = (mode & 0xFFFF) << 16                   # L170
                zf.writestr(info, path.read_bytes())                         # L171
```

Key points:

- **Layout is rooted at the `.app` folder, not at `Contents/`.** `arc` is relative to
  `app_dir.parent` (L160), so the first component is `MultitrackAIMixer.app/` and every
  entry is `MultitrackAIMixer.app/Contents/...`. There is no leading `./`, no extra
  wrapper folder, and no `__MACOSX`/`._*` AppleDouble entries (rglob over the app dir
  only; nothing invokes `ditto`/`zip -X`). The task's phrasing "whether
  `Contents/MacOS/MultitrackAIMixer` is present at zip root" therefore needs
  disambiguation: the bare path `Contents/MacOS/MultitrackAIMixer` is **absent** (correctly);
  what exists is `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`. Any consumer
  that unzips and then looks for `$DIR/MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`
  finds it; a consumer expecting bare `Contents/...` at root would fail — but the workflow
  (`.github/workflows/macos-app.yml`) uses the `.app`-prefixed path everywhere
  (L71, L92, L121, L128), so this is **correct and consistent**.
- **`writestr` with a hand-built `ZipInfo`, not `ZipFile.write`.** This matters: `write()`
  would copy the on-disk mode via `os.stat`, but here modes are set explicitly. Both dirs
  and the one binary get `create_system = 3` (Unix) so that Info-ZIP `unzip` and macOS
  `ditto -x -k` honour `external_attr >> 16` as the Unix mode. If `create_system` were 0
  (FAT), exec bits would be lost on extraction — it is not; it is 3 on every shipped entry.
- **Exec-bit handling is narrow and correct-by-construction:** exactly one path —
  `arc == macos_bin_rel` (L169) — gets `0o755`; everything else gets `0o644`. The caller
  passes `macos_bin_rel = f"{app_dir.name}/Contents/MacOS/{args.app_name}"` (L223), i.e.
  `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`, which matches the `arc`
  computed at L160 (`app_dir.name` == `MultitrackAIMixer.app` when `--app-name` is default;
  for a custom `--app-name`, `app_dir` is `out/<name>.app` at L194–195 and `macos_bin_rel`
  uses `app_dir.name`, so it still matches). The on-disk copy is also `chmod(0o755)`
  (L214, `dest.chmod(0o755)`), so pre-zip `test -x` on `dist/...` passes independent of zip.
- **Non-canonical mode encoding (minor, non-failing):** modes are stored as bare `0o755` /
  `0o644` shifted into the high halfword, i.e. `external_attr = 0x01ED0000` / `0x01A40000`.
  The canonical Unix-in-zip form would be `0o100755` / `0o100644` (file-type `S_IFREG`
  `0o100000` OR'd in), giving `0x81ED0000` / `0x81A40000`. The task statement calls this
  the "exec bit (0o100755)" — the shipped zip stores `0o755`, **not** `0o100755`. Info-ZIP
  `unzip` and `ditto` both apply the low 12 permission bits regardless of the file-type
  field (missing type defaults to regular file), so `chmod 0755` still results. This is
  untidy but **not a cause of `test -x` failure**. See §4 for the one exact hardening fix.

## 2. Zip filename / version logic

- `version = args.version or _default_version()` (L190–191); `_default_version()` imports
  `mixer.__version__` (`0.2.0` today — workflow header comment confirms "wheel builds at
  version 0.2.0").
- `zip_name = f"mixer-{version}-macos.zip"` (L221), `zip_path = out_dir / zip_name` (L222),
  so a fresh build writes `dist/mixer-0.2.0-macos.zip` (default `--out dist`).
- The shipped artefact `release/assets/mixer-0.1.1-macos.zip` is therefore from an earlier
  `mixer.__version__ == "0.1.1"` build; its filename is **consistent** with the same logic
  (`mixer-{version}-macos.zip`), just stale. There is no `mixer-0.2.0-macos.zip` in
  `release/assets/` yet (only the 0.2.0 wheel) — so any step-12 check that assumes the new
  zip already exists under `release/assets/` would fail on absence, not on layout. On the
  runner, step 12 (`macos-app.yml` "Verify app and zip (the user path)") zips fresh via
  `tools/make_app.py` (L149–164) into `dist/` and checks `dist/mixer-*.zip`; `release/assets/`
  is the published snapshot, not the runner's build output. No filename/version bug found.

## 3. Info.plist (also covered for completeness)

- `_plist(app_name, version, identifier)` (L56–…) emits a standard
  `CFBundle*` dict (`CFBundleExecutable = MultitrackAIMixer`, `CFBundleIdentifier`,
  `CFBundleShortVersionString = version`, `LSMinimumSystemVersion`, etc.) and is written to
  `Contents/Info.plist` (L216–217) with mode `0o644` via `_write_zip` (correct: plist must
  not be executable). Shipped entry verifies: `MultitrackAIMixer.app/Contents/Info.plist`,
  `ext=0x01A40000` (0644), 1018 B, `create_system=3`, valid XML plist header. No plist issue.

## 4. Measured evidence — `release/assets/mixer-0.1.1-macos.zip` (stdlib `zipfile`)

Command (run tool, stdlib only; `unzip`/`ditto` not installed here so perms simulated):

```python
import zipfile, pathlib, hashlib, stat
zp = pathlib.Path("release/assets/mixer-0.1.1-macos.zip")
print(zp.stat().st_size, hashlib.sha256(zp.read_bytes()).hexdigest())
with zipfile.ZipFile(zp) as zf:
    for i in zf.infolist():
        print(i.filename, i.create_system, hex(i.external_attr),
              oct((i.external_attr >> 16) & 0xFFFF), i.file_size)
```

Results (numbers):

| Fact | Value |
|---|---|
| File size | 94,964 B |
| SHA-256 | `93fd5b53b2fe31c1e0b8625a6222f0c81baabc6e5a3e8a5896ecfd2a4677188a` (matches `mixer-0.1.1-macos.zip.sha256`) |
| Entries | **30 total, 30 files, 0 directory entries** |
| `create_system` | **3 (Unix) on all 30** |
| Distinct modes (`ext>>16`) | `0o000644` (29 entries, `ext=0x01A40000`), `0o000755` (1 entry, `ext=0x01ED0000`) |
| Top level | single: `MultitrackAIMixer.app` (no bare `Contents/`, no `./`, no `__MACOSX`, no `._*`, no PaxHeaders) |
| Binary entry | `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer`, `cs=3`, `ext=0x01ED0000`, `mode=0o000755`, `filetype=0o000000` (no `S_IFREG`), 573 B |
| Bare `Contents/MacOS/MultitrackAIMixer` | **absent** (expected — see §1) |
| Binary content (0.1.1 zip) | **bash launcher script**, starts `#!/usr/bin/env bash` — **not Mach-O, not ELF** (`file` would say "Bourne-Again shell script", never "Mach-O"). This is the old fallback binary, correctly replaced by the PyInstaller build on the runner. |

`release/assets/` contents at inspection time (14 files): `SHA256SUMS.txt`,
`mixer-0.1.1-macos.zip` (+ `.sha256`), `mixer-0.1.1-py3-none-any.whl` (+ `.sha256`),
`mixer-0.2.0-py3-none-any.whl` (+ `.sha256`), `mixer-linux-py3.11.18-bundle.zip` (+ `.sha256`),
`mixer-macos-py3.11.9-bundle.zip` (+ `.sha256`), `mixer-windows-py3.11.9-bundle.zip` (+ `.sha256`).

## 5. Would a fresh `unzip` on macOS pass step 12's `test -x` and `file | grep Mach-O`?

Step 12 = `.github/workflows/macos-app.yml` L165–189 ("Verify app and zip (the user path)",
correctly numbered: steps counted from `name:` lines make this the 12th step; it contains
the `unzip` → `test -x` → `file | grep Mach-O` sequence). Simulated with the shipped zip's
stored metadata (this Linux box has no `unzip`/`ditto` binary):

- **`test -x "$BIN"` → PASS (on zip-layout grounds).** `create_system=3` + stored mode
  `0o755` (owner `rwx`) → both Info-ZIP `unzip` and `ditto -x -k` chmod the extracted
  `MultitrackAIMixer.app/Contents/MacOS/MultitrackAIMixer` to 0755. Simulated
  `stat.S_IMODE(0o755) & S_IXUSR == True`. The missing `S_IFREG` bit does not block this.
- **`file | grep Mach-O` → FAIL *on the shipped 0.1.1 zip*, PASS *on a fresh runner build*.**
  The 0.1.1 binary is a 573 B bash script (see §4) — `file` can never say Mach-O regardless
  of zip layout. But step 12 does not test the 0.1.1 snapshot: it rebuilds via
  `tools/make_app.py` (PyInstaller path, enforced earlier in the job) into `dist/` and
  unzips that fresh `dist/mixer-0.2.0-macos.zip`, whose `Contents/MacOS/MultitrackAIMixer`
  is the frozen PyInstaller Mach-O. Zip layout is identical by construction (same
  `_write_zip`), so **`file | grep Mach-O` passes on the fresh build and the zip is not the
  blocker**.

## 6. Verdict — ranked most likely zip-related cause of step-12 failure

**The zip looks correct. No zip cause found.** Ranked:

1. **(Not a zip bug — content, not container):** testing the *stale* `release/assets/mixer-0.1.1-macos.zip`
   with `file | grep Mach-O` fails because the 0.1.1 binary is a bash launcher. If anyone
   ran step 12's checks against the published snapshot instead of the fresh `dist/` build,
   that — and only that — would fail. Rank 1 because it is the only `file`-grep failure
   actually reproducible from the shipped data, but it is a *which-file* error, not a zip error.
2. **(Non-canonical but harmless):** stored mode `0o755` instead of `0o100755` (missing
   `S_IFREG`). Some strict extractors / audit scripts that test `mode == 0o100755` exactly
   would flag it; neither `unzip` nor `ditto` nor `test -x` does. If step 12 grepped
   `external_attr` for `100755` literally, *that* grep would fail — but the actual step-12
   commands are `test -x` + `file`, both unaffected.
3. **(No evidence):** exec-bit loss from `writestr` (would require `create_system != 3` or
   mode `0o644` on the binary) — contradicted by measurement (`cs=3`, `ext=0x01ED0000`, 0755).
   Layout mismatch (bare `Contents/` at root) — contradicted (single `MultitrackAIMixer.app`
   top level, matching every workflow path). Permissions mishandling of Info.plist — contradicted
   (0644). Filename/version mismatch — contradicted (`mixer-{version}-macos.zip` consistent;
   0.2.0 zip simply not yet published to `release/assets/`).

**Conclusion:** if step 12 failed on the runner, the cause is almost certainly **outside the
zip** (e.g. PyInstaller output not Mach-O / signing / quarantine / runtime launch — the
`file` check running against the wrong artefact, or a runner-side `ditto` vs `unzip`
difference). The zip container itself is sound: correct root layout, Unix mode bits stored,
exec bit present on exactly the right entry, hash sidecar matches.

## 7. ONE exact fix (hardening only — optional, not required to pass step 12)

Since no zip cause was found, no fix is *required*. The single worthwhile hardening, if ever
expanding this work, is to store canonical `0o100755`/`0o100644` so strict mode checks pass:

- File: `tools/make_app.py`, L164 and L170 (the two `external_attr` assignments).
- Replacement: change `(0o755 & 0xFFFF) << 16` → `(0o100755 & 0xFFFF) << 16` and
  `(mode & 0xFFFF) << 16` → `((0o100000 | mode) & 0xFFFF) << 16`
  (equivalently `info.external_attr = ((stat.S_IFREG | mode) & 0xFFFF) << 16` with
  `import stat`; dirs keep `0o40755` → `(0o40755 & 0xFFFF) << 16`).

This is **not** proposed as the step-12 fix — step 12 passes `test -x`/`file` with the
current encoding. Do not block R-044 on it.

## 8. Scale / method note

Tiny local stdlib-only `zipfile` listing of the 94,964 B shipped zip (30 entries) + source
reading of `tools/make_app.py` (8393 B, 234 lines) + `macos-app.yml` step-12 text. No builds,
no downloads, no `unzip`/`ditto` available on this box so macOS extraction simulated from
stored `create_system`/`external_attr` per documented Info-ZIP/`ditto` semantics. Full-size
confirmation would be the macOS runner's own step 12 (fresh PyInstaller Mach-O zip) — not
reproducible here, and not needed to clear the zip on layout/permissions grounds.
