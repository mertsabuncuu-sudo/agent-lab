#!/usr/bin/env bash
set -euo pipefail
# Install the CLI the documented way, then prove it runs. No API key is needed for --version.
npm i -g @opencode/cli@latest
command -v opencode
opencode --version
