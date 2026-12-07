#!/usr/bin/env bash
# Proves the INSTALLED wheel works: install it into a clean folder, then run the real commands from another folder,
# so nothing can be found in the source tree by accident. Exit code 0 means pass. Usage: install_check.sh path/to/wheel
set -euo pipefail
WHEEL="$(cd "$(dirname "${1:?usage: install_check.sh path/to/wheel}")" && pwd)/$(basename "$1")"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
python3 -m pip install --quiet --no-deps --no-index --target "$T/site" "$WHEEL"   # the package must come from the wheel; numpy from the system
cd "$T"
export PYTHONPATH="$T/site"
python3 -c "import mixer; assert str('$T/site') in mixer.__file__, mixer.__file__; print('imported from', mixer.__file__)"
python3 -m mixer synth --seed 7 --out stems --sr 16000 --duration 5 > /dev/null
python3 -m mixer run --stems stems --out out --sr 16000 > /dev/null
for f in mix.wav master.wav mix-plan.json mix-plan.md; do test -s "out/$f" || { echo "missing out/$f"; exit 1; }; done
python3 -m mixer report --plan out/mix-plan.json --out out/report.html > /dev/null
test -s out/report.html
python3 -m mixer --help > /dev/null
echo "install check passed: $(basename "$WHEEL")"
