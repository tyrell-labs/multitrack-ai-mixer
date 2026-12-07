**Multitrack AI Mixer 0.1.0 (pre-release).** An offline tool that helps you mix and master from the clean stems of a Logic Pro session.

**What it does:** reads a folder of stems, detects each instrument, proposes a chain per track, balances level and pan, masters to -14 LUFS / -1 dBTP, and writes rendered audio plus a plan (JSON and Markdown) you can recreate in Logic with its own plugins. Steer it with a reference, a preset or a prompt; fine-tune by hand or with English and Spanish commands (with undo); keep album profiles; work on short excerpts before applying to the whole song; open an interactive local report. Everything runs offline; the optional cloud mode is off by default.

**Verified:** all 33 requirements pass their checks, but at small scale: 5 to 10 second clips of generated test stems (instrument detection 180 of 180 on synthetic material).

**Known limits:** not yet tried on full-length real recordings. Splitting real songs into stems barely beats the plain mixture (+0.11 dB), so it is not a usable stem separator. It is a pure-Python package (needs Python and numpy); there are no native macOS or Windows builds yet and the Homebrew formula is a placeholder. The generative tier for regenerating poor recordings is not implemented; only the restoration tier is.
