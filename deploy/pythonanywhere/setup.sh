#!/usr/bin/env sh
# Run in a PythonAnywhere Bash console after cloning the repository.
set -eu
cd "$(dirname "$0")/../.."
python3.12 -m pip install --user --upgrade 'uv>=0.9'
"$HOME/.local/bin/uv" sync --locked --no-dev --python python3.12
mkdir -p db qdrant_data logs
"$PWD/.venv/bin/python" -m copilot.cli rebuild-index
