#!/usr/bin/env python3
"""Build a bundled-runtime MultitrackAIMixer.app (R-044) and zip it.

The only runtime shipped is the PyInstaller binary built from
mixer/app_main.py: the Python interpreter, the mixer package (including
numpy) and the mixer/ui assets are frozen into that one executable.
There is deliberately no script launcher fallback of any kind: if
PyInstaller is missing or the build fails, this script exits non-zero
loudly instead of producing a bundle that needs a system interpreter.

Usage:
    python tools/make_app.py [--version 0.2.0] [--out dist]
                             [--app-name NAME] [--identifier ID]

Outputs (under --out, default dist/):
    MultitrackAIMixer.app/        bundle (Contents/MacOS/<app-name> =
                                  the PyInstaller binary, executable)
    mixer-<version>-macos.zip     the .app tree, MacOS binary marked
                                  executable in the zip; sha256 printed

Stdlib only, plus PyInstaller available to the invoking interpreter.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_DIR_NAME = "MultitrackAIMixer.app"


def _arch() -> str:
    m = platform.machine().lower()
    if m in ("arm64", "aarch64"):
        return "arm64"
    if m in ("x86_64", "amd64"):
        return "x86_64"
    return "universal"


def _default_version() -> str:
    try:
        from mixer import __version__
        return __version__
    except Exception:
        return "0.0.0"


def _plist(app_name: str, version: str, identifier: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
\t<key>CFBundleDevelopmentRegion</key>
\t<string>en_US</string>
\t<key>CFBundleDisplayName</key>
\t<string>{app_name}</string>
\t<key>CFBundleExecutable</key>
\t<string>{app_name}</string>
\t<key>CFBundleIdentifier</key>
\t<string>{identifier}</string>
\t<key>CFBundleInfoDictionaryVersion</key>
\t<string>6.0</string>
\t<key>CFBundleName</key>
\t<string>{app_name}</string>
\t<key>CFBundlePackageType</key>
\t<string>APPL</string>
\t<key>CFBundleShortVersionString</key>
\t<string>{version}</string>
\t<key>CFBundleVersion</key>
\t<string>{version}</string>
\t<key>LSMinimumSystemVersion</key>
\t<string>11.0</string>
\t<key>NSHighResolutionCapable</key>
\t<true/>
\t<key>CFBundleSupportedPlatforms</key>
\t<array>
\t\t<string>MacOSX</string>
\t</array>
\t<key>LSArchitecturePriority</key>
\t<array>
\t\t<string>{_arch()}</string>
\t</array>
</dict>
</plist>
"""


def _readme(app_name: str, version: str) -> str:
    arch = _arch()
    return f"""{app_name} {version} ({arch})

Double-clickable app bundle. Unsigned (no notarisation) - first launch
may require right-click > Open, or: codesign --force --deep --sign - .
and clearing the quarantine attribute on the downloaded zip.

Bundled runtime: Contents/MacOS/{app_name} is a self-contained
PyInstaller executable. It bundles its own Python interpreter, the
mixer package (including numpy) and the mixer/ui web assets, so no
Python installation, no source tree and no network access are needed.
It starts the existing local mixer server on 127.0.0.1 (a free port
unless --port is given) and, unless --headless/--no-open is passed,
opens the mixer UI in the default browser. Stop it with SIGTERM or
SIGINT (Ctrl-C); it then exits cleanly.
"""


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _build_pyinstaller(app_name: str, out_dir: Path, target_arch: str | None = None) -> Path:
    name = app_name
    # --add-data bundles mixer/ui so the frozen server serves the real
    # UI; --distpath/--workpath keep all artefacts under --out.
    ui_src = REPO_ROOT / "mixer" / "ui"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--name", name,
        "--distpath", str(out_dir),
        "--workpath", str(out_dir / ".pyinstaller-work"),
        "--specpath", str(out_dir / ".pyinstaller-work"),
    ]
    if ui_src.is_dir():
        cmd += ["--add-data", f"{ui_src}{os.pathsep}mixer/ui"]
    if target_arch:
        # Force the Mach-O architecture explicitly (R-030/R-044 arm64 CI
        # fix): without this PyInstaller silently builds for whatever
        # arch the runner Python reports, which mismatched the matrix
        # file_arch_assert on the arm64 leg.
        cmd += ["--target-arch", target_arch]
    cmd.append(str(REPO_ROOT / "mixer" / "app_main.py"))
    print("running:", " ".join(cmd), flush=True)
    try:
        proc = subprocess.run(cmd, cwd=str(REPO_ROOT))
    except OSError as e:
        print(f"error: could not run PyInstaller: {e}", file=sys.stderr)
        return None
    if proc.returncode != 0:
        print(f"error: PyInstaller failed with exit code {proc.returncode}",
              file=sys.stderr)
        return None
    binary = out_dir / name
    if not binary.is_file():
        print(f"error: PyInstaller reported success but {binary} is missing",
              file=sys.stderr)
        return None
    return binary


def _write_zip(app_dir: Path, zip_path: Path, macos_bin_rel: str) -> None:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(app_dir.rglob("*")):
            arc = path.relative_to(app_dir.parent).as_posix()
            if path.is_dir():
                info = zipfile.ZipInfo(arc + "/")
                info.create_system = 3
                info.external_attr = ((0o40755) & 0xFFFF) << 16
                zf.writestr(info, b"")
            else:
                info = zipfile.ZipInfo(arc)
                info.create_system = 3
                mode = 0o755 if arc == macos_bin_rel else 0o644
                info.external_attr = ((0o100755 if mode == 0o755 else 0o100644) & 0xFFFF) << 16
                zf.writestr(info, path.read_bytes())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Build the bundled-runtime MultitrackAIMixer.app (R-044).")
    ap.add_argument("--version", default=None,
                    help="bundle version (default: mixer.__version__)")
    ap.add_argument("--out", default="dist",
                    help="output directory (default: dist)")
    ap.add_argument("--app-name", default="MultitrackAIMixer",
                    help="bundle / executable name")
    ap.add_argument("--identifier", default="com.multitrack-ai-mixer.MultitrackAIMixer",
                    help="CFBundleIdentifier")
    ap.add_argument("--target-arch", default=None, dest="target_arch",
                    help="PyInstaller --target-arch to force (e.g. arm64 or "
                         "x86_64); defaults to the host architecture "
                         "detected by _arch()")
    ap.add_argument("--wheel", default=None,
                    help="accepted for compatibility; ignored (the frozen "
                         "binary is built from the source tree)")
    args = ap.parse_args(argv)
    version = args.version or _default_version()
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = (Path.cwd() / out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    app_dir = out_dir / APP_DIR_NAME if args.app_name == "MultitrackAIMixer" \
        else out_dir / f"{args.app_name}.app"

    import importlib.util
    if importlib.util.find_spec("PyInstaller") is None:
        print("error: PyInstaller is not installed for "
              f"{sys.executable}; install it with: "
              f"{sys.executable} -m pip install 'pyinstaller>=6,<7'",
              file=sys.stderr)
        return 1

    binary = _build_pyinstaller(args.app_name, out_dir, args.target_arch or _arch())
    if binary is None:
        return 1

    macos_dir = app_dir / "Contents" / "MacOS"
    resources_dir = app_dir / "Contents" / "Resources"
    macos_dir.mkdir(parents=True, exist_ok=True)
    resources_dir.mkdir(parents=True, exist_ok=True)
    dest = macos_dir / args.app_name
    shutil.copyfile(binary, dest)
    dest.chmod(0o755)
    (app_dir / "Contents" / "Info.plist").write_text(
        _plist(args.app_name, version, args.identifier), encoding="utf-8")
    (resources_dir / "README.txt").write_text(
        _readme(args.app_name, version), encoding="utf-8")

    zip_name = f"mixer-{version}-macos-{_arch()}.zip"
    zip_path = out_dir / zip_name
    macos_bin_rel = f"{app_dir.name}/Contents/MacOS/{args.app_name}"
    _write_zip(app_dir, zip_path, macos_bin_rel)
    digest = _sha256(zip_path)
    print(f"app: {app_dir}")
    print(f"binary: {dest} ({dest.stat().st_size} bytes)")
    print(f"zip: {zip_path}")
    print(f"sha256: {digest}  {zip_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
