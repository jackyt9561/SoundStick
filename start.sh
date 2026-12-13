#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ] || [ ! -d web/node_modules ]; then
  npm run setup
fi
exec npm run dev

