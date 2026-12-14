#!/usr/bin/env bash
# 垃圾桶满溢 v2（高空强俯视 + 极小目标版）15 张小批量试跑脚本。
#
# 使用原版 Qwen-Image-2.1（base，40 步、不开 CFG，原生 1920×1088 → 1920×1080）。
# 固定写入隔离目录 $DATA_ROOT/outputs/data_trash_overflow_v2_n15/，不与首轮旧试跑目录混写，
# 方便与首轮结果直观对比视角高度与目标占比。
#
# 用法：
#   bash scripts/run_trash_overflow_small.sh              # 默认 2 张空闲卡，跑 15 张
#   N=3 bash scripts/run_trash_overflow_small.sh          # 3 张空闲卡并行加速
#   bash scripts/run_trash_overflow_small.sh --seed-salt 2
#
# 建议在 tmux 中运行：
#   tmux new -s trash_v2_small 'cd /data_1/shixi/shixi_gaoang/projects/qwen-image-turbo && bash scripts/run_trash_overflow_small.sh; bash'

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$SCRIPT_DIR/env.local.sh"
fi

DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
PILOT_OUT="${PILOT_OUT:-$DATA_ROOT/outputs/data_trash_overflow_v2_n15}"

N="${N:-2}" bash "$SCRIPT_DIR/run_trash_overflow.sh" \
    --small \
    --out "$PILOT_OUT" \
    "$@"
