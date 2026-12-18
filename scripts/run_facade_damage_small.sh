#!/usr/bin/env bash
# 楼外立面破损检测 v2 20 张小批量试跑脚本（全覆盖 7 建筑群 × 7 破损形态 × 4 无人机视角 × 4 光照）。
#
# 默认使用原版 Qwen-Image-2.1（base，40 步、不开 CFG，原生 1920×1088 裁边导出 1920×1080，不叠加锐化），
# 写入隔离目录 $DATA_ROOT/outputs/data_facade_damage_v2_n20/（与旧 data_second_batch 完全隔离，方便对比）；
# 传 --variant turbo 时写入 $DATA_ROOT/outputs/data_facade_damage_v2_turbo_n20/。
#
# 用法：
#   bash scripts/run_facade_damage_small.sh                       # 默认 2 张空闲卡，base 跑 20 张
#   bash scripts/run_facade_damage_small.sh --variant turbo       # Turbo 加速试跑 20 张
#   N=3 bash scripts/run_facade_damage_small.sh                   # 3 张空闲卡并行加速
#   bash scripts/run_facade_damage_small.sh --seed-salt 2
#
# 建议在 tmux 中运行：
#   tmux new -s facade_v2_small 'cd /data_1/shixi/shixi_gaoang/projects/qwen-image-turbo && bash scripts/run_facade_damage_small.sh; bash'

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ -f "$SCRIPT_DIR/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$SCRIPT_DIR/env.local.sh"
fi

DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
DEFAULT_PILOT="$DATA_ROOT/outputs/data_facade_damage_v2_n20"
for arg in "$@"; do
    if [ "$arg" = "turbo" ] || [ "$arg" = "--variant=turbo" ]; then
        DEFAULT_PILOT="$DATA_ROOT/outputs/data_facade_damage_v2_turbo_n20"
        break
    fi
done
PILOT_OUT="${PILOT_OUT:-$DEFAULT_PILOT}"

N="${N:-2}" bash "$SCRIPT_DIR/run_facade_damage.sh" \
    --small \
    --out "$PILOT_OUT" \
    "$@"
