#!/usr/bin/env bash
# 按 start_comfy.sh 实际选中的卡启动批量出图，一卡一个分片。
#
# 用法：
#   bash scripts/run_batch.sh                 # A+B 全量 400 张
#   bash scripts/run_batch.sh --task A        # 只跑任务 A
#   bash scripts/run_batch.sh --limit 5       # 每片只跑 5 张（试跑）
#   API_JSON=~/gaoang/workflows/xxx.json bash scripts/run_batch.sh
#
# 前置：bash scripts/start_comfy.sh 已把卡号写进 logs/active_cards。

set -u

LOG_DIR="${LOG_DIR:-$HOME/gaoang/logs}"
OUT_DIR="${OUT_DIR:-$HOME/gaoang/outputs/dataset_v1}"
API_JSON="${API_JSON:-$HOME/gaoang/workflows/qwen_turbo_t2i_api.json}"
PORT_BASE="${PORT_BASE:-8188}"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

CARDS_FILE="$LOG_DIR/active_cards"
if [ ! -s "$CARDS_FILE" ]; then
    echo "找不到 $CARDS_FILE，先跑：bash scripts/start_comfy.sh"
    exit 1
fi
if [ ! -f "$API_JSON" ]; then
    echo "找不到 API 工作流：$API_JSON"
    echo "在 ComfyUI 里「工作流 → 导出(API)」后传到该路径，或用 API_JSON=... 指定"
    exit 1
fi

# 只保留真正响应 HTTP 的实例，分片数必须等于可用实例数，否则会有分片没人跑
READY=""
for card in $(cat "$CARDS_FILE"); do
    if curl -s --max-time 3 "http://127.0.0.1:$((PORT_BASE + card))/system_stats" >/dev/null 2>&1; then
        READY="$READY $card"
    else
        echo "  [卡$card] 端口 $((PORT_BASE + card)) 无响应，本次不参与分片"
    fi
done
READY=$(echo "$READY" | xargs)
NUM=$(echo "$READY" | wc -w)
if [ "$NUM" -eq 0 ]; then
    echo "没有可用实例，先跑：bash scripts/start_comfy.sh"
    exit 1
fi

echo "可用实例 $NUM 个，卡：$READY"
echo "输出：$OUT_DIR"
echo "参数：$*"
echo

idx=0
PIDS=""
for card in $READY; do
    nohup python "$REPO_DIR/scripts/comfy_batch.py" \
        --api-json "$API_JSON" \
        --server "http://127.0.0.1:$((PORT_BASE + card))" \
        --num-shards "$NUM" --shard "$idx" \
        --out "$OUT_DIR" "$@" \
        > "$LOG_DIR/gen_$card.log" 2>&1 &
    PIDS="$PIDS $!"
    echo "  [卡$card] 分片 $idx/$NUM 已提交，日志 logs/gen_$card.log"
    idx=$((idx + 1))
done

echo
echo "查看进度：tail -f $LOG_DIR/gen_*.log"
echo "跑完后合并元数据：cd $OUT_DIR && cat metadata_shard*.jsonl > metadata.jsonl"

# go.sh 用 WAIT=1 让前台会话一直挂到全部跑完，断线也不影响
if [ "${WAIT:-0}" = "1" ]; then
    echo
    echo "等待所有分片结束（Ctrl-b d 可离开，任务继续跑）…"
    for pid in $PIDS; do wait "$pid"; done
    echo "全部分片结束。"
    if ls "$OUT_DIR"/metadata_shard*.jsonl >/dev/null 2>&1; then
        ( cd "$OUT_DIR" && cat metadata_shard*.jsonl > metadata.jsonl )
        python "$REPO_DIR/scripts/comfy_batch.py" --audit "$OUT_DIR"/metadata_shard*.jsonl
    fi
fi
