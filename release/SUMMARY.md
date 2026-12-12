Multitrack AI Mixer 0.2.0: offline CLI + local web UI for Logic Pro stems. Per-track chains, mix/master to -14 LUFS/-1 dBTP (BS.1770-4 gated).

macOS app (release/assets/mixer-0.2.0-macos.zip, 15201725 bytes, sha256 a1072ea94a32f5d8e344d911f0cda67be9c182b536dadc07c04801e0836fc18a): zip contains MultitrackAIMixer.app with x86_64 Intel Mach-O, bundled PyInstaller runtime, no system Python. Apple-silicon only via Rosetta 2.

Verified: 38/38 requirements incl. R-044; macOS CI run 48148495099 green; wheel installs cleanly, install_check.sh passes.

Unsigned: Gatekeeper blocks double-click — right-click → Open once. Limits: no MP3/FLAC decoder; separation barely beats mixture, no generative enhancement; cloud off by default.