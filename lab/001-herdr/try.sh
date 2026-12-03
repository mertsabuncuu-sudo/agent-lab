#!/usr/bin/env bash
set -euo pipefail
# Install herdr with the documented installer (no sudo; default dir ~/.local/bin)
curl -fsSL https://herdr.dev/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
# Prove it installed: --help prints usage and does not start the TUI
command -v herdr
herdr --help > /dev/null
echo "herdr smoke test passed"
