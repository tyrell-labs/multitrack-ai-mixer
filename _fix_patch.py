from pathlib import Path
p = Path("tools/make_app.py")
s = p.read_text()

old = "def _build_pyinstaller(app_name: str, out_dir: Path) -> Path:"
new = "def _build_pyinstaller(app_name: str, out_dir: Path, target_arch: str | None = None) -> Path:"
assert old in s, "sig"
s = s.replace(old, new, 1)

old = '    if ui_src.is_dir():\n        cmd += ["--add-data", f"{ui_src}{os.pathsep}mixer/ui"]\n    cmd.append(str(REPO_ROOT / "mixer" / "app_main.py"))'
new = ('    if ui_src.is_dir():\n'
       '        cmd += ["--add-data", f"{ui_src}{os.pathsep}mixer/ui"]\n'
       '    if target_arch:\n'
       '        # Force the Mach-O architecture explicitly (R-030/R-044 arm64 CI\n'
       '        # fix): without this PyInstaller silently builds for whatever\n'
       '        # arch the runner Python reports, which mismatched the matrix\n'
       '        # file_arch_assert on the arm64 leg.\n'
       '        cmd += ["--target-arch", target_arch]\n'
       '    cmd.append(str(REPO_ROOT / "mixer" / "app_main.py"))')
assert old in s, "cmd"
s = s.replace(old, new, 1)

old = '    ap.add_argument("--wheel", default=None,'
new = ('    ap.add_argument("--target-arch", default=None, dest="target_arch",\n'
       '                    help="PyInstaller --target-arch to force (e.g. arm64 or "\n'
       '                         "x86_64); defaults to the host architecture "\n'
       '                         "detected by _arch()")\n'
       '    ap.add_argument("--wheel", default=None,')
assert old in s, "arg"
s = s.replace(old, new, 1)

old = "    binary = _build_pyinstaller(args.app_name, out_dir)"
assert old in s, "call"
new = "    binary = _build_pyinstaller(args.app_name, out_dir, args.target_arch or _arch())"
s = s.replace(old, new, 1)

p.write_text(s)
print("make_app.py patched")

# --- workflow ---
w = Path(".github/workflows/macos-app.yml")
t = w.read_text()

# pin arm64 leg runner to macos-14 (Apple Silicon); keep file_arch_asserts strict
old_arm = "          - arch: arm64\n            runner: macos-latest"
assert old_arm in t, "arm runner"
t = t.replace(old_arm, "          - arch: arm64\n            runner: macos-14", 1)

# pass --target-arch ${{ matrix.arch }} in build step
old_build = "          python3 tools/make_app.py --out dist"
assert old_build in t, "build step"
t = t.replace(old_build, "          python3 tools/make_app.py --out dist --target-arch ${{ matrix.arch }}", 1)

# (3) wheel step: build-system requires setuptools>=61; `python -m build --wheel`
# without --no-isolation needs network for setuptools. Ensure setuptools+wheel
# are available in the install step so --no-isolation is safe, and add it.
old_install = "          pip install 'pyinstaller>=6,<7' numpy build"
assert old_install in t, "install step"
t = t.replace(old_install, "          pip install 'pyinstaller>=6,<7' numpy build setuptools wheel", 1)

old_wheel = "          python -m build --wheel"
assert old_wheel in t, "wheel step"
t = t.replace(old_wheel, "          python -m build --wheel --no-isolation", 1)

w.write_text(t)
print("macos-app.yml patched")
