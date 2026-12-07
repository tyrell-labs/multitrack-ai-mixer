**Multitrack AI Mixer 0.1.1 (pre-release).** An offline tool that helps you mix and master from the clean stems of a Logic Pro session.

**What it does:** reads a folder of stems, detects each instrument, proposes a chain per track, balances level and pan, masters to -14 LUFS / -1 dBTP, and writes rendered audio plus a plan (JSON and Markdown) you can recreate in Logic with its own plugins. Steer it with a reference, a preset or a prompt; fine-tune by hand or with English and Spanish commands (with undo); keep album profiles; work on short excerpts first; open an interactive local report. It runs offline; the cloud mode is optional and off by default.

**Changed since 0.1.0:** 0.1.0 could not finish `mixer run` once installed (its plan schemas were missing from the package). 0.1.1 fixes that, and every release is now checked by installing it into a clean folder and running the real commands. The same run on Linux and macOS gives byte-identical audio.

**Verified:** 33 requirements pass at small scale (5 to 10 s clips of generated stems). One loader test still fails (mp3 and flac without a decoder).

**Limits:** not tried on full-length real recordings. Splitting real songs into stems barely beats the plain mixture (+0.11 dB), so it is not a usable separator. No native macOS or Windows builds yet; the Homebrew formula has a real URL+sha256 for v0.1.1. Generative enhancement is not implemented.
