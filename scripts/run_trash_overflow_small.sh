#!/usr/bin/env bash
# 垃圾桶满溢 v3（中焦 45~65m 强俯视 + 1:1 真实物理比例版）15 张小批量试跑脚本。
#
# 使用原版 Qwen-Image-2.1（base，40 步、不开 CFG，原生 1920×1088 → 1920×1080）。
# 固定写入隔离目录 $DATA_ROOT/outputs/data_trash_overflow_v3_n15/，不与 v1/v2 旧试跑目录混写，
# 方便直观对比垃圾桶与电动车/小汽车的 1:1 物理比例。
#
# 用法：
#   bash scripts/run_trash_overflow_small.sh              # 默认 2 张空闲卡，跑 15 张
#   N=3 bash scripts/run_trash_overflow_small.sh          # 3 张空闲卡并行加速
#   bash scripts/run_trash_overflow_small.sh --seed-salt 2
#
# 建议在 tmux 中运行：
#   tmux new -s trash_v3_small 'cd /data_1/shixi/shixi_gaoang/projects/qwen-image-turbo && bash scripts/run_trash_overflow_small.sh; bash'

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$SCRIPT_DIR/env.local.sh"
fi

DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
DEFAULT_PILOT="$DATA_ROOT/outputs/data_trash_overflow_v3_n15"
for arg in "$@"; do
    if [ "$arg" = "turbo" ] || [ "$arg" = "--variant=turbo" ]; then
        DEFAULT_PILOT="$DATA_ROOT/outputs/data_trash_overflow_v3_turbo_n15"
        break
    fi
done
PILOT_OUT="${PILOT_OUT:-$DEFAULT_PILOT}"

N="${N:-2}" bash "$SCRIPT_DIR/run_trash_overflow.sh" \
    --small \
    --out "$PILOT_OUT" \
    "$@"
