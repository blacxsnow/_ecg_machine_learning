#!/usr/bin/env bash
# Initialise the pinned ECG Workbench submodule.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

git submodule update --init --recursive tools/ecg-workbench
echo "ECG Workbench ready at $ROOT/tools/ecg-workbench"
