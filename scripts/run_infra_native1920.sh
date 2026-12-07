#!/usr/bin/env bash
# Three-class aerial text-to-image supervisor. Only GPUs 0,1,2,3,5,7 are eligible.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
. "$ROOT/scripts/lib_npu.sh"
[ ! -f "$ROOT/scripts/env.local.sh" ] || . "$ROOT/scripts/env.local.sh"
DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
MODEL="${MODEL:-${MODEL_DIR:-$DATA_ROOT/models/Qwen-Image-2.1-Turbo}}"
LOG_DIR="${LOG_DIR:-$DATA_ROOT/logs}"
PY_BIN="${PYTHON:-${ENV_PREFIX:-$DATA_ROOT/environments/qwen-npu}/bin/python}"
if [ ! -x "$PY_BIN" ]; then PY_BIN="$(command -v python || true)"; fi
if [ -z "$PY_BIN" ] || ! "$PY_BIN" -c 'import torch, torch_npu' >/dev/null 2>&1; then echo "需要安装 torch/torch_npu 的 Python"; exit 1; fi
if [ ! -f "$MODEL/model_index.json" ]; then echo "模型目录不可用：$MODEL"; exit 1; fi
mkdir -p "$LOG_DIR"
INFO=$("$PY_BIN" "$ROOT/scripts/gen_infra_native1920.py" --dry-run "$@") || { printf '%s\n' "$INFO"; exit 1; }
OUT=$(printf '%s\n' "$INFO" | sed -n 's/^OUT_DIR=//p')
EXPECTED=$(printf '%s\n' "$INFO" | sed -n 's/^EXPECTED=//p')
TASK=""
for ((i=1; i<=$#; i++)); do
  if [ "${!i}" = "--task" ]; then j=$((i + 1)); TASK="${!j}"; break; fi
done
TARGET="$OUT"
if [ -n "$TASK" ]; then
  EXPECTED=$(printf '%s\n' "$INFO" | sed -n "s/^EXPECTED_${TASK}=//p")
  TARGET="$OUT/$TASK"
fi
echo "计划 $EXPECTED 张 → $OUT；仅从卡 0,1,2,3,5,7 中并行选择最多两张；卡 4、6 禁用。"
declare -A JOBS=()
eligible=(0 1 2 3 5 7)
pick() {
  local c u best= bestu=999999 busy pid
  for c in "${eligible[@]}"; do
    busy=0
    for pid in "${!JOBS[@]}"; do [ "${JOBS[$pid]}" = "$c" ] && busy=1; done
    [ "$busy" -eq 1 ] && continue
    u=$(hbm_used "$c"); [[ "$u" =~ ^[0-9]+$ ]] || continue
    if [ "$u" -lt "$bestu" ] && [ "$u" -le "${SKIP_IF_USED_MB:-14000}" ]; then best="$c"; bestu="$u"; fi
  done
  [ -n "$best" ] && echo "$best"
}
launch() {
  local card="$1"; shift
  ASCEND_RT_VISIBLE_DEVICES="$card" PYTORCH_NPU_ALLOC_CONF=expandable_segments:True \
    nohup "$PY_BIN" "$ROOT/scripts/gen_infra_native1920.py" --dynamic --model "$MODEL" --device npu:0 "$@" \
    >> "$LOG_DIR/infra_native1920_card${card}.log" 2>&1 &
  JOBS[$!]="$card"; echo "worker 卡$card pid=$!"
}
round=0
while [ "$(find "$TARGET" -type f -name '*.png' 2>/dev/null | wc -l)" -lt "$EXPECTED" ]; do
  if [ "${#JOBS[@]}" -eq 0 ]; then
    round=$((round+1)); [ "$round" -le "${MAX_ROUNDS:-8}" ] || { echo "达到重试轮数上限"; exit 1; }
    find "$OUT" \( -name '*.lck' -o -name '*.fail' -o -name '*.tmp' \) -delete 2>/dev/null
    while [ "${#JOBS[@]}" -lt 2 ]; do card=$(pick) || break; launch "$card" "$@"; sleep "${LAUNCH_GAP:-45}"; done
    if [ "${#JOBS[@]}" -eq 0 ]; then echo "候选卡当前繁忙，60秒后重试"; sleep 60; fi
  fi
  sleep 15
  for pid in "${!JOBS[@]}"; do
    if ! kill -0 "$pid" 2>/dev/null; then wait "$pid"; rc=$?; echo "卡${JOBS[$pid]}退出码=$rc"; unset 'JOBS[$pid]'; fi
  done
done
wait
echo "完成：$OUT"
