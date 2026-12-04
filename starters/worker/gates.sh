#!/usr/bin/env bash
# Deterministic gates for the worker starter.
# With dependencies installed, also run: npm run lint && npm test && npm run build
set -euo pipefail
cd "$(dirname "$0")"
node scripts/check-conventions.mjs
if [ -d node_modules ]; then
  npm test
  npm run lint
  npm run build
fi
