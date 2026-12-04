#!/usr/bin/env bash
# Dynamic NPU supervisor for the strict-prompt native-1920 Formal100 dataset.

set -u
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
. "$REPO_DIR/scripts/lib_npu.sh"
if [ -f "$REPO_DIR/scripts/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$REPO_DIR/scripts/env.local.sh"
fi

DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
MODEL="${MODEL:-${MODEL_DIR:-$DATA_ROOT/models/Qwen-Image-2.1-Turbo}}"
INPUT_DIR="${INPUT_DIR:-$DATA_ROOT/references/formal100}"
LOG_DIR="${LOG_DIR:-$DATA_ROOT/logs}"
PY_BIN="${PYTHON:-${ENV_PREFIX:-$DATA_ROOT/environments/qwen-npu}/bin/python}"
N="${N:-3}"
MAX_ROUNDS="${MAX_ROUNDS:-8}"
SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-14000}"
RAM_MIN_GB="${RAM_MIN_GB:-36}"
LAUNCH_GAP="${LAUNCH_GAP:-45}"
mkdir -p "$LOG_DIR"

case "$N" in
    ''|*[!0-9]*|0) echo "N 必须是正整数（当前：$N）"; exit 1 ;;
esac

if [ ! -x "$PY_BIN" ]; then PY_BIN="$(command -v python || true)"; fi
if [ -z "$PY_BIN" ] || ! "$PY_BIN" -c 'import torch, torch_npu' >/dev/null 2>&1; then
    echo "需要已安装 torch 和 torch_npu 的 Python 环境。当前解释器：$PY_BIN"; exit 1
fi
if [ ! -f "$MODEL/model_index.json" ]; then echo "模型目录不可用：$MODEL"; exit 1; fi
if [ ! -d "$INPUT_DIR" ]; then echo "参考图目录不可用：$INPUT_DIR"; exit 1; fi

INFO=$("$PY_BIN" "$REPO_DIR/scripts/gen_accident.py" --dry-run --input-dir "$INPUT_DIR" "$@") || {
    echo "计划展开失败："; printf '%s\n' "$INFO"; exit 1; }
EXPECTED=$(printf '%s\n' "$INFO" | grep '^EXPECTED=' | cut -d= -f2)
OUT_DIR=$(printf '%s\n' "$INFO" | grep '^OUT_DIR=' | cut -d= -f2-)
EXPECTED_REAR_END=$(printf '%s\n' "$INFO" | grep '^EXPECTED_rear_end=' | cut -d= -f2)
EXPECTED_SIDESWIPE=$(printf '%s\n' "$INFO" | grep '^EXPECTED_sideswipe=' | cut -d= -f2)
EXPECTED_BARRIER=$(printf '%s\n' "$INFO" | grep '^EXPECTED_barrier=' | cut -d= -f2)
EXPECTED_CHAIN=$(printf '%s\n' "$INFO" | grep '^EXPECTED_chain=' | cut -d= -f2)
if [ -z "$EXPECTED" ] || [ -z "$OUT_DIR" ] || [ -z "$EXPECTED_REAR_END" ] || \
   [ -z "$EXPECTED_SIDESWIPE" ] || [ -z "$EXPECTED_BARRIER" ] || [ -z "$EXPECTED_CHAIN" ]; then
    echo "计划输出缺字段"; exit 1
fi
echo "计划 $EXPECTED 张 → $OUT_DIR；输入背景：$INPUT_DIR；worker 上限：$N"

done_count() {
    local total=0 task expected count
    for task in rear_end sideswipe barrier chain; do
        case "$task" in
            rear_end) expected="$EXPECTED_REAR_END" ;;
            sideswipe) expected="$EXPECTED_SIDESWIPE" ;;
            barrier) expected="$EXPECTED_BARRIER" ;;
            chain) expected="$EXPECTED_CHAIN" ;;
        esac
        count=$(find "$OUT_DIR/$task" -maxdepth 1 -type f -name '*.png' 2>/dev/null | wc -l)
        if [ "$count" -gt "$expected" ]; then count="$expected"; fi
        total=$((total + count))
    done
    echo "$total"
}
host_free_gb() { awk '/^MemAvailable:/{printf "%d", $2/1048576; exit}' /proc/meminfo 2>/dev/null; }
declare -A PID2CARD=()

free_card() {
    local exclude="|" c used best="" best_used=999999 ram
    ram=$(host_free_gb)
    if [ -n "$ram" ] && [ "$ram" -lt "$RAM_MIN_GB" ]; then return 1; fi
    for c in "${PID2CARD[@]}"; do exclude="$exclude$c|"; done
    for c in 0 1 2 3 4 5 6 7; do
        case "$exclude" in *"|$c|"*) continue ;; esac
        used=$(hbm_used "$c"); [ -z "$used" ] && continue
        if [ "$used" -lt "$best_used" ]; then best_used=$used; best=$c; fi
    done
    [ -n "$best" ] && [ "$best_used" -le "$SKIP_IF_USED_MB" ] && echo "$best"
}

launch() {
    local card="$1" pid; shift
    echo -e "\n===== $(date '+%F %T') accident-native1920 worker card=$card args=$* =====" >> "$LOG_DIR/accident_native1920_card$card.log"
    ASCEND_RT_VISIBLE_DEVICES="$card" PYTORCH_NPU_ALLOC_CONF=expandable_segments:True \
        nohup "$PY_BIN" "$REPO_DIR/scripts/gen_accident.py" --dynamic \
        --model "$MODEL" --input-dir "$INPUT_DIR" --device npu:0 "$@" \
        >> "$LOG_DIR/accident_native1920_card$card.log" 2>&1 &
    pid=$!; PID2CARD[$pid]=$card
    echo "启动事故图生图 worker：卡$card pid=$pid；日志 $LOG_DIR/accident_native1920_card$card.log"
    sleep "$LAUNCH_GAP"
}

round=0
while true; do
    completed=$(done_count)
    [ "$completed" -ge "$EXPECTED" ] && break
    if [ "${#PID2CARD[@]}" -eq 0 ]; then
        if [ "$((round + 1))" -gt "$MAX_ROUNDS" ]; then
            echo "达到最大重试轮数；未完成 $((EXPECTED - completed)) 张。查看日志和 *.fail 后重跑。"; exit 1
        fi
        find "$OUT_DIR" \( -name '*.lck' -o -name '*.fail' -o -name '*.tmp' \) -delete 2>/dev/null
        while [ "${#PID2CARD[@]}" -lt "$N" ]; do
            card=$(free_card) || break
            launch "$card" "$@"
        done
        if [ "${#PID2CARD[@]}" -eq 0 ]; then
            echo "暂时没有满足条件的卡或主机内存不足，60 秒后重试"; sleep 60; continue
        fi
        round=$((round + 1))
    fi
    sleep 15
    need_refill=0; soft_fail=0
    for pid in "${!PID2CARD[@]}"; do
        if ! kill -0 "$pid" 2>/dev/null; then
            wait "$pid"; rc=$?
            echo "worker pid=$pid card=${PID2CARD[$pid]} exit=$rc complete=$(done_count)/$EXPECTED"
            unset "PID2CARD[$pid]"
            if [ "$rc" -ne 0 ]; then need_refill=1; [ "$rc" -ne 42 ] && soft_fail=1; fi
        fi
    done
    if [ "$soft_fail" -eq 1 ]; then sleep 30; fi
    if [ "$need_refill" -eq 1 ] && [ "${#PID2CARD[@]}" -gt 0 ]; then
        while [ "${#PID2CARD[@]}" -lt "$N" ]; do
            [ "$(done_count)" -ge "$EXPECTED" ] && break
            card=$(free_card) || break
            launch "$card" "$@"
        done
    fi
done

echo "计划图片已全部落盘：$(done_count)/$EXPECTED；等待 worker 退出"
wait
find "$OUT_DIR" -name '*.tmp' -delete 2>/dev/null
echo "产物目录：$OUT_DIR"
