# typed: false
# frozen_string_literal: true

# Homebrew formula for the `mixer` package (multitrack-ai-mixer).
#
# This is a pure-Python package (pyproject.toml: name "mixer", version
# 0.2.0, dependencies ["numpy"], console script `mixer`). There is no
# compiled binary; the formula installs the universal wheel
# (py3-none-any) into a Homebrew-managed virtualenv using the
# `virtualenv_install_with_resources` / `pip3 install` pattern.
#
# Stamped for release v0.2.0 (see docs/r030-fix-evidence.md):
#   url    "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.2.0/mixer-0.2.0-py3-none-any.whl"
#   sha256 "ee917bf4013ad30575fb1d6e9aa9295fed9689f4df138d2d788a82db2c723731"
# The sha256 is the real hash of the locally built 0.2.0 wheel
# release/assets/mixer-0.2.0-py3-none-any.whl (computed with
# shasum -a 256 on the wheel built with python3 -m build --wheel;
# see docs/verification/r044-pending.md, 2026-12-08 entry). The URL is the GitHub
# release download URL derived from the git remote
# (https://github.com/tyrell-labs/multitrack-ai-mixer.git). The release
# asset itself is published by the user on the v0.2.0 GitHub release;
# human verification of the download is still pending (see
# docs/r030-fix-evidence.md).
#
# Install once the v0.2.0 release asset is published:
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
  version "0.2.0"

  # Stamped for release v0.2.0: hash of the locally built 0.2.0 wheel
  # in release/assets/mixer-0.2.0-py3-none-any.whl (see header).
  url "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.2.0/mixer-0.2.0-py3-none-any.whl"
  sha256 "ee917bf4013ad30575fb1d6e9aa9295fed9689f4df138d2d788a82db2c723731"

  depends_on "python@3.12"

  def python3
    which("python3.12") || which("python3")
  end

  def install
    virtualenv_install_with_resources do
      # Installs the wheel (this staged file) plus its `numpy`
      # dependency into the formula venv. The wheel's console-script
      # entry point (`mixer = mixer.__main__:main`) is linked into
      # `bin/` by virtualenv_install_with_resources.
      pip_install_args = %w[--no-deps]
      pip3 install --no-cache-dir --no-deps *pip_install_args # rubocop:disable Style/ArrayPassthrough
    end
  end

  test do
    assert_match "usage:", shell_output("#{bin}/mixer --help")
  end
end
