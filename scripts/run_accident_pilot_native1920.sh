#!/usr/bin/env bash
# 40-image pilot: 10 evenly spaced Formal100 backgrounds × rear-end × 4 seeds.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$SCRIPT_DIR/env.local.sh"
fi
DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
N="${N:-1}" bash "$SCRIPT_DIR/run_accident_batch_native1920.sh" \
    --task rear_end --background-limit 10 --seed-count 4 \
    --out "$DATA_ROOT/outputs/traffic_accident_pilot40_strict1920_v3"
