# typed: false
# frozen_string_literal: true

# Homebrew formula for the `mixer` package (multitrack-ai-mixer).
#
# This is a pure-Python package (pyproject.toml: name "mixer", version
# 0.1.0, dependencies ["numpy"], console script `mixer`). There is no
# compiled binary; the formula installs the universal wheel
# (py3-none-any) into a Homebrew-managed virtualenv using the
# `virtualenv_install_with_resources` / `pip3 install` pattern.
#
# TO_BE_STAMPED -- no release URL or sha256 yet:
#   There is no published release artifact for this private repository
#   (releases need user approval; see BRIEF.md), so the `version`, `url`
#   and `sha256` below are TO_BE_STAMPED placeholders, not a real
#   download. Do not install from this formula as-is. At release time
#   stamp them with:
#     python3 scripts/stamp_formula.py --version <ver> --url <wheel-url> \
#         --sha256 <64-hex-digits from the wheel .sha256 sidecar>
#   (or pass a JSON file with version/url/sha256 keys). Example:
#     url "https://github.com/<owner>/<repo>/releases/download/v0.1.0/mixer-0.1.0-py3-none-any.whl"
#     sha256 "<64-hex-digits from mixer-0.1.0-py3-none-any.whl.sha256>"
#
# Install once a real wheel URL exists:
#   brew install --formula formula/mixer.rb
#   # or, after copying this file into a tap's Formula/ directory:
#   brew install <tap>/mixer
#
# The project has no LICENSE / LICENSE-MIT / LICENSE-APACHE file and
# pyproject.toml declares no license field, so no `license` stanza is
# set here: Homebrew requires an SPDX expression and none is declared
# for the code (data licences live in LICENSES.md; see README.md).
# Add `license "SPDX-Expression"` here once the project picks one.

class Mixer < Formula
  desc "Phase-1 analysis core: deterministic synth, stem loader, rule detector, descriptors"
  homepage "https://github.com/ELDON/multitrack-ai-mixer"
  version "TO_BE_STAMPED_VERSION"

  # TO_BE_STAMPED at release time (see header); scripts/stamp_formula.py fills these.
  url "TO_BE_STAMPED_URL"
  sha256 "TO_BE_STAMPED_SHA256"

  depends_on "python@3.12"

  def python3
    which("python3.12") || which("python3")
  end

  def install
    virtualenv_install_with_resources do
      # Installs the wheel (this staged file) plus its `numpy`
      # dependency into the formula venv. The wheel's console-script
      # entry point (`mixer = mixer.__main__:main` in pyproject.toml)
      # is linked as `mixer` in HOMEBREW_PREFIX/bin by Homebrew.
      %w[numpy].each do |dep|
        pip_install Formula[dep].opt_libexec
      end
      pip_install buildpath.glob("*.whl") do
        "--no-deps"
      end
    end
  end

  test do
    assert_match "usage:", shell_output("#{bin}/mixer --help")
  end
end
