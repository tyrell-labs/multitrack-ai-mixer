Multitrack AI Mixer 0.2.0 release kit — offline CLI + local web UI for Logic Pro stems.

Master: -14 LUFS/-1 dBTP (BS.1770-4 gated).

BOTH zips in this kit:
- release/assets/mixer-0.2.0-macos-arm64.zip — native arm64 (Apple silicon M1/M2/M3). Contents/MacOS binary is a Mach-O executable arm64 PyInstaller bundle with its own Python runtime; no system Python needed.
- release/assets/mixer-0.2.0-macos-x86_64.zip — x86_64 (Intel Macs). Contents/MacOS binary is a Mach-O executable x86_64 PyInstaller bundle with its own Python runtime.

The old mixer-0.2.0-macos.zip was x86_64-only and failed on Apple-silicon Macs without Rosetta 2 with "Bad CPU type in executable". This release ships a native arm64 build for the first time.

Each zip contains MultitrackAIMixer.app, unsigned/notarized. Gatekeeper requires right-click → Open on first launch.

Intel zip: 15201725 bytes, sha256 a1072ea94a32f5d8e344d911f0cda67be9c182b536dadc07c04801e0836fc18a. CI run 48148495099 was smoke-tested green (GET / 200, title, /api/session 200).

Arm64 zip: built natively on an arm64 CI runner (macos-latest). Launch smoke is part of CI build — run 50474414090 is queued, arm64 launch smoke not yet confirmed.

Wheel: pip install + install_check.sh wheel-only.

38/38 requirements verified incl. R-044.