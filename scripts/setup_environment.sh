#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJECT_PYTHON="${1:-python3}"
cd "$PROJECT_ROOT"
if [ ! -x .venv/bin/python ]; then
  "$PROJECT_PYTHON" -c 'import sys; assert (3, 10) <= sys.version_info[:2] < (3, 14), "Use Python 3.10-3.13; Python 3.12 is recommended"'
  "$PROJECT_PYTHON" -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install --no-deps -e .
.venv/bin/python scripts/prepare_data.py
.venv/bin/python scripts/check_environment.py
