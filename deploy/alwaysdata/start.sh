#!/usr/bin/env sh
# Alwaysdata User program site command: sh deploy/alwaysdata/start.sh
set -eu
cd "$(dirname "$0")/../.."
export DB_PATH="${DB_PATH:-$PWD/db/quickbasket.db}"
export QDRANT_PATH="${QDRANT_PATH:-$PWD/qdrant_data}"
exec "$PWD/.venv/bin/uvicorn" copilot.api:create_app --factory --host "$IP" --port "$PORT"
