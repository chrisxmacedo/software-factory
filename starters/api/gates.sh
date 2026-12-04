#!/usr/bin/env bash
# Deterministic gates for the API starter. Database tests stay skipped until
# SUPABASE_TEST_URL and TEST_SCHEMA are set; see docs/HUMAN_GUIDE.md.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="${HOME}/.local/bin:${PATH}"
python3 -m pytest --noconftest -o addopts= -p no:cacheprovider -q tests/test_conventions.py
if command -v ruff >/dev/null 2>&1; then
  ruff check --no-cache --select T20,S105,S106,S107 src
fi
