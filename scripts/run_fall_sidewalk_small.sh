#!/usr/bin/env bash
# 人员倒地检测与人行道车辆占用小批量试跑脚本（每类 10 张，共 20 张；每类前 10 张 100% 覆盖全部 8 场景 × 6 形态/姿态 × 4 视角 × 5 光照）。
#
# 默认使用原版 Qwen-Image-2.1（base，40 步、不开 CFG，原生 1920×1088 裁边导出 1920×1080，不叠加锐化），
# 写入隔离目录 $DATA_ROOT/outputs/data_fall_sidewalk_v5_n10/；
# 传 --variant turbo 时写入 $DATA_ROOT/outputs/data_fall_sidewalk_v5_turbo_n10/。
#
# 用法：
#   bash scripts/run_fall_sidewalk_small.sh                          # 默认 2 张空闲卡，base 跑两类各 10 张（共 20 张）
#   bash scripts/run_fall_sidewalk_small.sh --task person_fall       # 只试跑人员倒地 10 张
#   bash scripts/run_fall_sidewalk_small.sh --task sidewalk_parking  # 只试跑人行道车辆占用 10 张
#   bash scripts/run_fall_sidewalk_small.sh --variant turbo          # Turbo 加速试跑（共 20 张）
#   N=3 bash scripts/run_fall_sidewalk_small.sh                      # 3 张空闲卡并行加速
#   bash scripts/run_fall_sidewalk_small.sh --seed-salt 2
#
# 建议在 tmux 中运行：
#   tmux new -s fall_sw_small 'cd /data_1/shixi/shixi_gaoang/projects/qwen-image-turbo && bash scripts/run_fall_sidewalk_small.sh; bash'

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$SCRIPT_DIR/env.local.sh"
fi

DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
DEFAULT_PILOT="$DATA_ROOT/outputs/data_fall_sidewalk_v5_n10"
for arg in "$@"; do
    if [ "$arg" = "turbo" ] || [ "$arg" = "--variant=turbo" ]; then
        DEFAULT_PILOT="$DATA_ROOT/outputs/data_fall_sidewalk_v5_turbo_n10"
        break
    fi
done
PILOT_OUT="${PILOT_OUT:-$DEFAULT_PILOT}"

N="${N:-2}" bash "$SCRIPT_DIR/run_fall_sidewalk.sh" \
    --small \
    --out "$PILOT_OUT" \
    "$@"
