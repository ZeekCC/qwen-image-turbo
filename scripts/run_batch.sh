#!/usr/bin/env bash
# 批量出图：动态挑 N 张最空的卡（默认 2 张），一卡一个进程、一卡一个分片。
#
# 用法：
#   bash scripts/run_batch.sh                 # A/B/C 全量 4500 张（每类 1500）
#   bash scripts/run_batch.sh --small         # 小批量预览：每类 20 张（自动写到 <OUT_DIR>_smoke，不污染全量）
#   bash scripts/run_batch.sh --count 100     # 每类 100 张
#   bash scripts/run_batch.sh --task A        # 只跑任务 A
#   bash scripts/run_batch.sh --keep-source   # 额外保留 2K 原图（默认只留 1080p 交付图）
#   bash scripts/run_batch.sh --seed-salt 2   # 换种子补图（质检淘汰后用）
#   N=3 bash scripts/run_batch.sh             # 用 3 张卡
#   CARDS="4 6" bash scripts/run_batch.sh     # 指定卡号，跳过自动挑选
#   WAIT=1 bash scripts/run_batch.sh          # 前台等全部结束并统计（go.sh 用）
#
# 单个进程调试（不用本脚本）：
#   ASCEND_RT_VISIBLE_DEVICES=4 python scripts/gen_images.py --device npu:0 --limit 1

set -u

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=scripts/lib_npu.sh
. "$REPO_DIR/scripts/lib_npu.sh"
# 服务器专属路径（不入库）
if [ -f "$REPO_DIR/scripts/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$REPO_DIR/scripts/env.local.sh"
fi

N="${N:-2}"
CARDS="${CARDS:-auto}"
SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-20000}"
MODEL="${MODEL:-${MODEL_DIR:-${DATA_ROOT:-$HOME/gaoang}/models/Qwen-Image-2.1-Turbo}}"
OUT_DIR_EXPLICIT="${OUT_DIR:-}"
OUT_DIR="${OUT_DIR:-${DATA_ROOT:-$HOME/gaoang}/outputs/dataset_v3}"
LOG_DIR="${LOG_DIR:-${DATA_ROOT:-$HOME/gaoang}/logs}"
mkdir -p "$LOG_DIR"

# --small 预览用独立目录：预览的 20 张每类与全量的前 20 个 id 提示词不同，
# 写进同一个目录会让全量续跑按 id 跳过预览图，造成图文不对应。显式给了 OUT_DIR 则不动。
IS_SMALL=0
for _a in "$@"; do
    [ "$_a" = "--small" ] && IS_SMALL=1
done
if [ "$IS_SMALL" = "1" ] && [ -z "$OUT_DIR_EXPLICIT" ]; then
    OUT_DIR="${OUT_DIR%/}_smoke"
fi

if [ "$CARDS" = "auto" ]; then
    echo "== 当前卡占用 =="
    show_cards
    CARDS=$(pick_cards "$N" "$SKIP_IF_USED_MB")
else
    CARDS=$(echo "$CARDS" | tr ' ' '\n')
fi
CARDS=$(echo "$CARDS" | xargs)
NUM=$(echo "$CARDS" | wc -w)
if [ "$NUM" -eq 0 ]; then
    echo "没有可用卡（已用都超过 ${SKIP_IF_USED_MB}MB）。稍后再试，或放宽 SKIP_IF_USED_MB。"
    exit 1
fi

echo "== 本次占用 $NUM 张：$CARDS =="
echo "输出：$OUT_DIR"
echo "参数：$*"
echo

idx=0
PIDS=""
for card in $CARDS; do
    ASCEND_RT_VISIBLE_DEVICES="$card" PYTORCH_NPU_ALLOC_CONF=expandable_segments:True \
        nohup python "$REPO_DIR/scripts/gen_images.py" \
        --model "$MODEL" --device npu:0 \
        --num-shards "$NUM" --shard "$idx" \
        --out "$OUT_DIR" "$@" \
        > "$LOG_DIR/gen_$card.log" 2>&1 &
    PIDS="$PIDS $!"
    echo "  [卡$card] 分片 $idx/$NUM 已提交，日志 logs/gen_$card.log"
    idx=$((idx + 1))
done

echo
echo "查看进度：tail -f $LOG_DIR/gen_*.log"

if [ "${WAIT:-0}" = "1" ]; then
    echo
    echo "等待所有分片结束（Ctrl-b d 可离开，任务继续跑）…"
    for pid in $PIDS; do wait "$pid"; done
    echo "全部分片结束。"
    if ls "$OUT_DIR"/metadata_shard*.jsonl >/dev/null 2>&1; then
        ( cd "$OUT_DIR" && cat metadata_shard*.jsonl > metadata.jsonl )
        python "$REPO_DIR/scripts/gen_images.py" --audit "$OUT_DIR"/metadata_shard*.jsonl
    fi
fi
