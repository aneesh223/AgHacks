#!/usr/bin/env bash
# Rebuild the code index for this repo. Run from the repo root:
#   bash tools/codeindex/build_index.sh [repo-root]
# Stdlib Python only; no services, no API keys.
set -euo pipefail
ROOT="${1:-.}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python3 "$SCRIPT_DIR/index.py" --root "$ROOT"
