# typed: false
# frozen_string_literal: true

# Homebrew formula for the `mixer` package (multitrack-ai-mixer).
#
# This is a pure-Python package (pyproject.toml: name "mixer", version
# 0.1.1, dependencies ["numpy"], console script `mixer`). There is no
# compiled binary; the formula installs the universal wheel
# (py3-none-any) into a Homebrew-managed virtualenv using the
# `virtualenv_install_with_resources` / `pip3 install` pattern.
#
# Stamped for release v0.1.1 (see docs/r030-fix-evidence.md):
#   url    "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
#   sha256 "45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055"
# The sha256 is the hash of release/assets/mixer-0.1.1-py3-none-any.whl
# computed locally (docs/r030-fix-evidence.md). The URL is the GitHub
# release download URL derived from the git remote
# (https://github.com/tyrell-labs/multitrack-ai-mixer.git). The release
# asset itself is published by the user on the v0.1.1 GitHub release;
# human verification of the download is still pending (see
# docs/r030-fix-evidence.md).
#
# Install once the v0.1.1 release asset is published:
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
  version "0.1.1"

  # Stamped for v0.1.1 (see header / docs/r030-fix-evidence.md).
  url "https://github.com/tyrell-labs/multitrack-ai-mixer/releases/download/v0.1.1/mixer-0.1.1-py3-none-any.whl"
  sha256 "45559ffefbbf2d0f4bdde77415ea0e78c72aa0f72354fb6006cbc4c4df2c3055"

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
