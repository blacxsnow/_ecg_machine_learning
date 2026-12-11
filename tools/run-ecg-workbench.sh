#!/usr/bin/env bash
# Launch the pinned ECG Workbench submodule against this project's linked datasets.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORKBENCH="$ROOT/tools/ecg-workbench"
LINKS="$ROOT/datasets/ecg-workbench-links"

if [ ! -f "$WORKBENCH/workbench/app.py" ]; then
  echo "ECG Workbench submodule is not initialised: $WORKBENCH" >&2
  echo "Run: $ROOT/tools/setup-workbench.sh" >&2
  exit 1
fi

if [ ! -d "$LINKS" ]; then
  echo "Missing links directory: $LINKS" >&2
  exit 1
fi

export ECG_DATA_DIR="$LINKS"

# Optional signal-audit review queue. Point ECG_REVIEW_QUEUE at another CSV to
# use a different queue; the viewer starts without one when the file is absent.
REVIEW_QUEUE="${ECG_REVIEW_QUEUE:-$ROOT/results/tables/full_signal_audit/workbench_review_queue.csv}"
if [ -f "$REVIEW_QUEUE" ]; then
  export ECG_REVIEW_QUEUE="$REVIEW_QUEUE"
fi

cd "$WORKBENCH"
exec conda run --no-capture-output -n medresearch \
  python -m workbench.app --host 127.0.0.1 --port 5001 "$@"
