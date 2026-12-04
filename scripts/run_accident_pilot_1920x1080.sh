#!/usr/bin/env bash
# 40-image comparison pilot at the final 1920x1080 output resolution.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$SCRIPT_DIR/env.local.sh"
fi
DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
N="${N:-1}" bash "$SCRIPT_DIR/run_accident_batch.sh" \
    --task rear_end --background-limit 10 --seed-count 4 \
    --render-width 1920 --render-height 1080 \
    --out "$DATA_ROOT/outputs/traffic_accident_pilot40_1920x1080"
