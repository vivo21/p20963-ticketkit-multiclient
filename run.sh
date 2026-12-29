#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3.13}"

if [ "$#" -eq 0 ]; then
  exec "$PYTHON_BIN" "$ROOT/verifier/run.py" --candidate "$ROOT/multiclient"
fi

exec "$PYTHON_BIN" "$ROOT/verifier/run.py" "$@"
