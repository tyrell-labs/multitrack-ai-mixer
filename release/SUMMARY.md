**Multitrack AI Mixer 0.2.0.** An offline CLI + local web UI mixer: it mixes and masters from the clean stems of a Logic Pro session, proposing an editable chain per track, balancing level and pan, and mastering to -14 LUFS / -1 dBTP (BS.1770-4 gated).

37 of 38 requirements are verified; R-044 (a real macOS app) is NOT yet verified — no macOS CI evidence has been captured, so the .app bundled in mixer-0.2.0-macos.zip (once published by the macOS CI run) is a bundled-runtime build pending Mac verification, not a verified macOS app. The 0.2.0 Python wheel (mixer-0.2.0-py3-none-any.whl) installs cleanly and runs (see release/install.json and docs/verification/r044-pending.md).

Honest limits: MP3/FLAC without a decoder is not supported by the loader. Separation barely beats the mixture (+0.11 dB) and is not a usable separator. Generative enhancement is not implemented. Cloud features are off by default.
