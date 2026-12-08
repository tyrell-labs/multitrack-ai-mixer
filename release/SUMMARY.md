**Multitrack AI Mixer 0.1.1.** An offline tool that mixes and masters from the clean stems of a Logic Pro session.

It reads a folder of stems, detects each instrument, proposes an editable chain per track, balances level and pan, and masters to -14 LUFS / -1 dBTP (BS.1770-4 gated). All 38 requirements are verified. Those targets were met on generated stems and on a real 60.7-second, 48 kHz song, which measured -14.0 LUFS / -2.07 dBTP.

CI is green on macOS, Linux and Windows. You get a real Mac app in mixer-0.1.1-macos.zip, a Python wheel that installs cleanly and runs, and a listening pack with before/after audio.

Honest limits: MP3/FLAC without a decoder is not supported by the loader. Separation barely beats the mixture (+0.11 dB) and is not a usable separator. Generative enhancement is not implemented. Cloud features are off by default.