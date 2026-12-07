#!/usr/bin/env python3
"""Build an unsigned MultitrackAIMixer.app bundle (R-044) and zip it as *-macos*.zip.

Tiny and honest: a macOS .app is a bundle directory — Info.plist +
Contents/MacOS launcher + Contents/Resources README. No signing, no notarisation,
no token needed. The MacOS launcher invokes `python3 -m mixer --help` (or
`python3 -m mixer report ...` when launched with a plan argument), so it proves
the bundle on any machine with Python 3.11+ without a GUI runtime.

Usage:
    python3 tools/make_app.py [--version 0.1.1] [--out DISTDIR]
                              [--wheel PATH] [--app-name NAME]

Outputs (under --out, default dist/):
    MultitrackAIMixer.app/      the bundle (also the zip root)
    MultitrackAIMixer-macos.zip the zipped bundle, ready for upload

Stdlib only.
"""

from __future__ import annotations
import argparse
import hashlib
import platform
import re
import shutil
import sys
import zipfile
from pathlib import Path

APP_DIR_NAME = "MultitrackAIMixer.app"
ZIP_NAME = "MultitrackAIMixer-macos.zip"

LAUNCHER = """#!/usr/bin/env bash
# MultitrackAIMixer launcher (unsigned, no notarisation).
# CI/headless:  MacOS/MultitrackAIMixer --help  -> python3 -m mixer --help
# With a plan:  MacOS/MultitrackAIMixer <plan.json> <out.html>
#               -> python3 -m mixer report --plan <plan.json> --out <out.html>
set -euo pipefail
J0="$(cd "$(dirname "$0")" && pwd)"
R0="$(dirname "$J0")"
export PYTHONPATH="${R0}/Resources/mixer-payload${PYTHONPATH:+:$PYTHONPATH}"
if [ "$#" -eq 2 ] && [ -f "$1" ]; then
  exec python3 -m mixer report --plan "$1" --out "$2"
fi
exec python3 -m mixer --help
"""


def _pick_version(args: argparse.Namespace) -> str:
    if args.version:
        return args.version
    try:
        from mixer import __version__ as v

        return str(v)
    except Exception:  # pragma: no cover - fallback for tarball without package
        m = re.search(r'^version\s*=\s*"([^"]+)"',
                      Path(__file__).resolve().parent.parent.joinpath("pyproject.toml").read_text(),
                      re.M)
        return m.group(1) if m else "0.0.0"


def _arch() -> str:
    m = platform.machine().lower()
    if m in ("arm64", "aarch64"):
        return "arm64"
    if m in ("x86_64", "amd64"):
        return "x86_64"
    return "universal"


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

Double-clickable macOS app bundle. Unsigned (no notarisation) — first launch may
require right-click > Open, or: codesign --force --deep --sign - .  / xattr -dr com.apple.quarantine .

What it does: the Contents/MacOS/{app_name} launcher runs `python3 -m mixer --help`.
With two arguments (plan.json, report.html) it runs `python3 -m mixer report`.
That is the same CLI the CI job proves headless on macos-latest.

Requirements: macOS 11+, Python 3.11+ on PATH, numpy installed
(python3 -m pip install numpy). No app-store entitlements, no network calls.

SHA-256 is printed by tools/make_app.py when it builds the zip.
"""


def _resolve_payload(app_dir: Path, wheel: str | None) -> Path:
    """Place the mixer package in Contents/Resources/mixer-payload/mixer/."""
    payload = app_dir / "Contents" / "Resources" / "mixer-payload"
    if wheel:
        wheel_path = Path(wheel)
        if not wheel_path.exists():
            # Accept an unexpanded glob (quoted "dist/*.whl") as well as a
            # shell-expanded single path: expand relative to cwd, else dist/.
            candidates = sorted(Path(".").glob(wheel)) or sorted(Path("dist").glob("*.whl"))
            if candidates:
                wheel_path = candidates[0]
            else:
                raise SystemExit(f"--wheel {wheel}: not found")
        with zipfile.ZipFile(wheel_path) as z:
            keep = [n for n in z.namelist()
                    if n.startswith("mixer/") or n.endswith(".dist-info/METADATA")]
            for n in keep:
                z.extract(n, payload)
        print(f"payload: extracted {len(keep)} files from {wheel}")
        return payload
    src = Path(__file__).resolve().parent.parent / "mixer"
    if not src.is_dir():
        raise SystemExit("mixer/ package not found next to tools/make_app.py")
    dest = payload / "mixer"
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    print(f"payload: copied {dest} from source tree")
    return payload


def _write_zip(app_dir: Path, zip_path: Path) -> None:
    files = [p for p in sorted(app_dir.rglob("*")) if p.is_file()]
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for f in files:
            arc = f"{app_dir.name}/{f.relative_to(app_dir).as_posix()}"
            info = zipfile.ZipInfo(arc)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # unix
            info.external_attr = ((0o755 if "MacOS/" in arc else 0o644) << 16)
            z.writestr(info, f.read_bytes())
    print(f"zip: {zip_path} ({zip_path.stat().st_size} bytes, {len(files)} files)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version")
    ap.add_argument("--out", default="dist")
    ap.add_argument("--wheel")
    ap.add_argument("--app-name", default=APP_DIR_NAME[:-4])
    ap.add_argument("--identifier", default="com.multitrackai.mixer")
    args = ap.parse_args(argv)

    version = _pick_version(args)
    app_name = args.app_name
    app_dir = Path(args.out) / f"{app_name}.app"
    if app_dir.exists():
        shutil.rmtree(app_dir)
    (app_dir / "Contents" / "MacOS").mkdir(parents=True, exist_ok=True)
    (app_dir / "Contents" / "Resources").mkdir(parents=True, exist_ok=True)

    _resolve_payload(app_dir, args.wheel)

    (app_dir / "Contents" / "Info.plist").write_text(
        _plist(app_name, version, args.identifier), encoding="utf-8")

    launcher = app_dir / "Contents" / "MacOS" / app_name
    launcher.write_text(LAUNCHER.replace("MultitrackAIMixer", app_name), encoding="utf-8")
    launcher.chmod(0o755)

    (app_dir / "Contents" / "Resources" / "README.txt").write_text(
        _readme(app_name, version), encoding="utf-8")

    # Default zip name must match the workflow artifact path
    # (dist/MultitrackAIMixer-macos.zip); custom --app-name gets its own.
    zip_path = Path(args.out) / (ZIP_NAME if app_name == APP_DIR_NAME[:-4] else f"{app_name}-macos.zip")
    _write_zip(app_dir, zip_path)
    print(f"sha256: {hashlib.sha256(zip_path.read_bytes()).hexdigest()}  {zip_path.name}")
    print(f"app: {app_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
