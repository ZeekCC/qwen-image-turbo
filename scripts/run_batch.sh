#!/usr/bin/env bash
# 批量出图：动态挑 N 张最空的卡（默认 2 张），一卡一个进程、一卡一个分片。
#
# 用法：
#   bash scripts/run_batch.sh                 # A/B/C 全量 4500 张（每类 1500）
#   bash scripts/run_batch.sh --mini          # 小批量验收：每类 110 张（写到 <OUT_DIR>_mini）
#   bash scripts/run_batch.sh --small         # 小批量预览：每类 20 张（写到 <OUT_DIR>_smoke）
#   bash scripts/run_batch.sh --count 100     # 每类 100 张（写到 <OUT_DIR>_n100）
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
# 挑卡阈值：这台机器空闲卡的 HBM 基线占用约 12.4~13 GB（驱动 + 常驻），
# 2K 渲染峰值约 52 GB，所以只挡"明显有别人大任务"的卡（>14 GB）。
SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-14000}"
MODEL="${MODEL:-${MODEL_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/models/Qwen-Image-2.1-Turbo}}"
# 全量写 dataset_v3；--small / --mini / --count 由 gen_images.py 自动改写到 <OUT_DIR>_smoke /
# _mini / _n{N}，避免小批量的 id 与全量前若干个 id 混写。
OUT_DIR="${OUT_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/outputs/dataset_v3}"
LOG_DIR="${LOG_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/logs}"
mkdir -p "$LOG_DIR"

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
    echo "没有可用卡（已用都超过 ${SKIP_IF_USED_MB}MB）。稍后再试，或指定 CARDS=\"6 7\"、或放宽 SKIP_IF_USED_MB。"
    exit 1
fi

# 2K 直出的峰值约 52 GB；卡上剩余不足 53 GB 时，VAE 解码那一下（要 5~6 GB 连续显存）必 OOM。
# 这里自动补 --vae-tiling，并把 tile 放大到 1024 以减少接缝；元数据会记 vae_tiling=true，便于质检抽查。
EXTRA_ARGS=""
NEED_FREE_MB="${NEED_FREE_MB:-53000}"
TIGHT=""
for card in $CARDS; do
    used=$(hbm_used "$card")
    [ -z "$used" ] && continue
    [ $((65536 - used)) -lt "$NEED_FREE_MB" ] && TIGHT="$TIGHT $card"
done
case " $* " in
    *" --vae-tiling "*|*" --offload "*) : ;;
    *)
        if [ -n "$TIGHT" ]; then
            EXTRA_ARGS="--vae-tiling --tile-size ${TILE_SIZE:-1024}"
            echo "注意：卡${TIGHT} 剩余 HBM 不足以直出 2K（峰值约 52GB），自动追加 $EXTRA_ARGS"
        fi
        ;;
esac

echo "== 本次占用 $NUM 张：$CARDS =="
echo "输出：$OUT_DIR"
echo "参数：$* $EXTRA_ARGS"
echo

idx=0
PIDS=""
for card in $CARDS; do
    ASCEND_RT_VISIBLE_DEVICES="$card" PYTORCH_NPU_ALLOC_CONF=expandable_segments:True \
        nohup python "$REPO_DIR/scripts/gen_images.py" \
        --model "$MODEL" --device npu:0 \
        --num-shards "$NUM" --shard "$idx" \
        --out "$OUT_DIR" "$@" $EXTRA_ARGS \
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
    # 小批量（--small / --mini / --count）由 gen_images.py 自动写到 <OUT_DIR>_smoke / _mini / _nN，
    # 这里按实际落盘目录找元数据。
    MERGED=""
    for d in "$OUT_DIR" "$OUT_DIR"_*; do
        [ -d "$d" ] || continue
        if ls "$d"/metadata_shard*.jsonl >/dev/null 2>&1; then
            MERGED="$d"
        fi
    done
    if [ -n "$MERGED" ]; then
        echo "产物目录：$MERGED"
        ( cd "$MERGED" && cat metadata_shard*.jsonl > metadata.jsonl )
        python "$REPO_DIR/scripts/gen_images.py" --audit "$MERGED"/metadata_shard*.jsonl
    fi
fi
