#!/usr/bin/env bash
# Launch the vendored ECG Workbench against this project's linked datasets.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORKBENCH="$ROOT/tools/ecg-workbench"
LINKS="$ROOT/datasets/ecg-workbench-links"

if [ ! -d "$LINKS" ]; then
  echo "Missing links directory: $LINKS" >&2
  exit 1
fi

export ECG_DATA_DIR="$LINKS"
cd "$WORKBENCH"
exec conda run --no-capture-output -n medresearch \
  python -m workbench.app --host 127.0.0.1 --port 5001 "$@"
