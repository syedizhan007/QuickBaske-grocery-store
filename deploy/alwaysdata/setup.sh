#!/usr/bin/env sh
# Run once from SSH after selecting Python 3.12 for the alwaysdata account.
set -eu
cd "$(dirname "$0")/../.."
python -m pip install --user uv
"$HOME/.local/bin/uv" sync --locked --no-dev
mkdir -p db qdrant_data logs
"$PWD/.venv/bin/python" -m copilot.cli rebuild-index
