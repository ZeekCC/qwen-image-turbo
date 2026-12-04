#!/usr/bin/env bash
# 40-image pilot: 10 evenly spaced Formal100 backgrounds × rear-end × 4 seeds.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
N="${N:-1}" bash "$SCRIPT_DIR/run_accident_batch.sh" \
    --task rear_end --background-limit 10 --seed-count 4
