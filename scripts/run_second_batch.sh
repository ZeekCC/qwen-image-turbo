#!/usr/bin/env bash
# data_second_batch 动态多卡出图 supervisor。
#
# 工作方式：
#   1. 从 gen_second_batch.py --dry-run 解析计划总数与输出目录；
#   2. 挑 N 张最空的卡（默认 3），每卡启动一个 --dynamic worker（队列认领：.png 跳过、
#      .lck 原子认领、.fail 标记失败，已跑过的图自动跳过）；
#   3. 轮询收割：worker 异常退出（含连续 OOM 退出码 42）→ 立刻挑一张当前最空的卡补上，
#      实现"某张卡显存不够就动态切换到显存充裕的卡"；
#   4. 全部计划文件完成后退出；worker 全灭但计划未完时清残余锁/失败标记开新一轮
#      （最多 MAX_ROUNDS 轮，防止确定性错误死循环）。
#
# 用法：
#   bash scripts/run_second_batch.sh                # 全量：每类 1400 张 → data_second_batch/
#   bash scripts/run_second_batch.sh --task pine_wilt # 只跑一类
#   N=4 bash scripts/run_second_batch.sh            # 用 4 张卡
#
# --small 可生成每类 20 张的隔离预览集。
#
# 建议在 tmux 里跑，断线不掉：
#   tmux new -s gen 'bash scripts/run_second_batch.sh; bash'

set -u

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=scripts/lib_npu.sh
. "$REPO_DIR/scripts/lib_npu.sh"
# 服务器专属路径（不入库）：MODEL / LOG_DIR 等
if [ -f "$REPO_DIR/scripts/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$REPO_DIR/scripts/env.local.sh"
fi

N="${N:-3}"
MAX_ROUNDS="${MAX_ROUNDS:-8}"
# 挑卡阈值：空闲卡 HBM 基线约 12.4~13 GB（驱动 + 常驻），2K 渲染峰值约 52 GB，
# 所以只挡"明显有别人大任务"的卡（>14 GB）；worker 内部还有显存预检 + OOM 换卡兜底。
SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-14000}"
DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
MODEL="${MODEL:-${MODEL_DIR:-$DATA_ROOT/models/Qwen-Image-2.1-Turbo}}"
LOG_DIR="${LOG_DIR:-$DATA_ROOT/logs}"
# 每个 worker 各自往宿主内存里装一份权重（约 30 GB），3 个同时加载容易把宿主内存打满被 OOM 杀掉，
# 所以加间隔错峰启动；宿主可用内存低于 RAM_MIN_GB 时先不启新 worker。
LAUNCH_GAP="${LAUNCH_GAP:-45}"
RAM_MIN_GB="${RAM_MIN_GB:-36}"
PY_BIN="${PYTHON:-}"
ENV_PREFIX="${ENV_PREFIX:-$DATA_ROOT/environments/qwen-npu}"
# 解释器优先级：$PYTHON > env.local.sh 里的 ENV_PREFIX/bin/python > PATH 里的 python。
# 走 ENV_PREFIX 是为了绕开 tmux 服务器在 (base) 环境下起、新会话继承旧 PATH 导致
# ModuleNotFoundError: No module named 'torch' 的问题。
if [ -z "$PY_BIN" ] && [ -n "${ENV_PREFIX:-}" ] && [ -x "$ENV_PREFIX/bin/python" ]; then
    PY_BIN="$ENV_PREFIX/bin/python"
fi
[ -z "$PY_BIN" ] && PY_BIN="$(command -v python || true)"
mkdir -p "$LOG_DIR"

if [ -z "$PY_BIN" ]; then
    echo "找不到 python，请先激活 conda 环境"; exit 1
fi
# 关键前置检查：worker 用 nohup 启动，一旦解释器不在 conda 环境里就会
# ModuleNotFoundError: No module named 'torch'，这里提前判掉，别等 8 轮空转。
if ! "$PY_BIN" -c 'import torch, torch_npu' >/dev/null 2>&1; then
    echo "当前 python 没有 torch/torch_npu：$PY_BIN"
    echo "先激活环境再跑：conda activate $DATA_ROOT/environments/qwen-npu"
    echo "或在 env.local.sh 里写好 ENV_PREFIX，或显式指定：PYTHON=/path/to/python bash scripts/run_second_batch.sh"
    exit 1
fi
if [ ! -f "$MODEL/model_index.json" ]; then
    echo "模型目录不对：$MODEL（需要 diffusers 目录格式，含 model_index.json）"
    exit 1
fi
echo "python: $PY_BIN"

# ---- 解析计划（dry-run 不加载模型，秒回）----
INFO=$("$PY_BIN" "$REPO_DIR/scripts/gen_second_batch.py" --dry-run "$@") || {
    echo "计划展开失败："; printf '%s\n' "$INFO"; exit 1; }
EXPECTED=$(printf '%s\n' "$INFO" | grep '^EXPECTED=' | cut -d= -f2)
OUT_DIR=$(printf '%s\n' "$INFO" | grep '^OUT_DIR=' | cut -d= -f2-)
EXPECTED_PINE_WILT=$(printf '%s\n' "$INFO" | grep '^EXPECTED_pine_wilt=' | cut -d= -f2)
EXPECTED_FOREST_FIRE_TRACE=$(printf '%s\n' "$INFO" | grep '^EXPECTED_forest_fire_trace=' | cut -d= -f2)
EXPECTED_FACADE_DAMAGE=$(printf '%s\n' "$INFO" | grep '^EXPECTED_facade_damage=' | cut -d= -f2)
EXPECTED_STRAW_BURN_TRACE=$(printf '%s\n' "$INFO" | grep '^EXPECTED_straw_burn_trace=' | cut -d= -f2)
EXPECTED_SLOPE_COLLAPSE=$(printf '%s\n' "$INFO" | grep '^EXPECTED_slope_collapse=' | cut -d= -f2)
EXPECTED_SLOPE_ROCKFALL=$(printf '%s\n' "$INFO" | grep '^EXPECTED_slope_rockfall=' | cut -d= -f2)
if [ -z "$EXPECTED" ] || [ -z "$OUT_DIR" ] || [ -z "$EXPECTED_PINE_WILT" ] || \
   [ -z "$EXPECTED_FOREST_FIRE_TRACE" ] || [ -z "$EXPECTED_FACADE_DAMAGE" ] || \
   [ -z "$EXPECTED_STRAW_BURN_TRACE" ] || [ -z "$EXPECTED_SLOPE_COLLAPSE" ] || \
   [ -z "$EXPECTED_SLOPE_ROCKFALL" ]; then
    echo "解析计划失败（缺少总数、输出目录或类别数量）"; exit 1
fi
echo "== 计划 $EXPECTED 张 → $OUT_DIR（目标 $N 张卡，挑卡阈值 ${SKIP_IF_USED_MB}MB）=="

# Check the exact sequential IDs in this plan. Unrelated PNGs cannot make an
# incomplete plan look complete, including when --task or --limit is used.
done_count() {
    local total=0 t expected id padded
    for t in pine_wilt forest_fire_trace facade_damage straw_burn_trace slope_collapse slope_rockfall; do
        case "$t" in
            pine_wilt) expected="$EXPECTED_PINE_WILT" ;;
            forest_fire_trace) expected="$EXPECTED_FOREST_FIRE_TRACE" ;;
            facade_damage) expected="$EXPECTED_FACADE_DAMAGE" ;;
            straw_burn_trace) expected="$EXPECTED_STRAW_BURN_TRACE" ;;
            slope_collapse) expected="$EXPECTED_SLOPE_COLLAPSE" ;;
            slope_rockfall) expected="$EXPECTED_SLOPE_ROCKFALL" ;;
        esac
        for ((id=1; id<=expected; id++)); do
            printf -v padded '%04d' "$id"
            [ -f "$OUT_DIR/$t/${t}_${padded}.png" ] && total=$((total + 1))
        done
    done
    echo "$total"
}

declare -A PID2CARD=()

# 宿主可用内存（GB），读不到返回空
host_free_gb() { awk '/^MemAvailable:/{printf "%d", $2/1048576; exit}' /proc/meminfo 2>/dev/null; }

# 挑一张当前最空、且未被我们 worker 占用的卡；没有返回非零
free_card() {
    local exclude="|" c u best="" bestu=999999 ram
    ram=$(host_free_gb)
    if [ -n "$ram" ] && [ "$ram" -lt "$RAM_MIN_GB" ]; then
        echo "[$(date '+%T')] 宿主可用内存 ${ram}GB < ${RAM_MIN_GB}GB，暂不启新 worker" >&2
        return 1
    fi
    for c in "${PID2CARD[@]}"; do exclude="$exclude$c|"; done
    for c in 0 1 2 3 4 5 6 7; do
        case "$exclude" in *"|$c|"*) continue ;; esac
        u=$(hbm_used "$c"); [ -z "$u" ] && continue
        if [ "$u" -lt "$bestu" ]; then bestu=$u; best=$c; fi
    done
    [ -n "$best" ] && [ "$bestu" -le "$SKIP_IF_USED_MB" ] && echo "$best"
}

launch() {
    local card="$1" pid
    shift                      # 去掉卡号，剩下的才是给 gen_second_batch.py 的参数
    echo -e "\n===== $(date '+%F %T') 启动 worker：卡$card，python=$PY_BIN，参数=$* =====" \
        >> "$LOG_DIR/second_batch_card$card.log"   # 分隔线：日志是追加的，便于区分历次运行
    # expandable_segments 减少碎片；worker 内部做显存预检与 OOM 自动 tiling / 换卡
    ASCEND_RT_VISIBLE_DEVICES="$card" PYTORCH_NPU_ALLOC_CONF=expandable_segments:True \
        nohup "$PY_BIN" "$REPO_DIR/scripts/gen_second_batch.py" --dynamic \
        --model "$MODEL" --device npu:0 "$@" \
        >> "$LOG_DIR/second_batch_card$card.log" 2>&1 &
    pid=$!
    PID2CARD[$pid]=$card
    echo "[$(date '+%T')] 卡$card worker 启动（pid $pid），日志 $LOG_DIR/second_batch_card$card.log"
    sleep "$LAUNCH_GAP"   # 错峰：避免多个 worker 同时把权重装进宿主内存
}

round=0
while true; do
    ndone=$(done_count)
    if [ "$ndone" -ge "$EXPECTED" ]; then break; fi

    # 无存活 worker：开新一轮（清残余锁/失败标记/临时残片，让上一轮崩掉的图重跑）。
    # 只有真正发起了 worker 的轮才计数（round++）；"等空闲卡/等内存"的等待轮不烧 MAX_ROUNDS。
    if [ "${#PID2CARD[@]}" -eq 0 ]; then
        if [ "$((round + 1))" -gt "$MAX_ROUNDS" ]; then
            echo "已达最大轮数 $MAX_ROUNDS，仍有 $((EXPECTED - ndone)) 张未完成（见 *.fail 与日志），排查后重跑本命令即可。"
            exit 1
        fi
        find "$OUT_DIR" \( -name '*.lck' -o -name '*.fail' -o -name '*.tmp' \) -delete 2>/dev/null
        while [ "${#PID2CARD[@]}" -lt "$N" ]; do
            card=$(free_card) || break
            launch "$card" "$@"
        done
        if [ "${#PID2CARD[@]}" -eq 0 ]; then
            echo "[$(date '+%T')] 暂无空闲卡（>${SKIP_IF_USED_MB}MB 视为被占）或宿主内存不足，60s 后重试（不计轮数）"
            sleep 60
            continue
        fi
        round=$((round + 1))
        echo "[$(date '+%T')] 第 $round 轮：${#PID2CARD[@]} 个 worker，已完成 $ndone/$EXPECTED"
    fi

    sleep 15

    # 收割退出的 worker；有异常退出（含 42 换卡）就补到新卡
    need_refill=0
    soft_fail=0
    if [ "${#PID2CARD[@]}" -gt 0 ]; then
        for p in "${!PID2CARD[@]}"; do
            if ! kill -0 "$p" 2>/dev/null; then
                wait "$p"; rc=$?
                echo "[$(date '+%T')] 卡${PID2CARD[$p]} worker 退出（pid $p，码 $rc），已完成 $(done_count)/$EXPECTED"
                unset "PID2CARD[$p]"
                if [ "$rc" -ne 0 ]; then
                    need_refill=1
                    # 42 是连续 OOM，应立刻换卡；其他非零多是配置/参数错误，退避一下避免刷日志
                    [ "$rc" -ne 42 ] && soft_fail=1
                fi
            fi
        done
    fi
    if [ "$soft_fail" -eq 1 ]; then
        echo "[$(date '+%T')] 检测到非 OOM 异常退出，30s 后补位；先看日志：tail -n 40 $LOG_DIR/second_batch_card*.log"
        sleep 30
    fi
    if [ "$need_refill" -eq 1 ] && [ "${#PID2CARD[@]}" -gt 0 ]; then
        while [ "${#PID2CARD[@]}" -lt "$N" ]; do
            [ "$(done_count)" -ge "$EXPECTED" ] && break
            card=$(free_card) || break
            launch "$card" "$@"
        done
    fi
done

echo "计划完成：$(done_count)/$EXPECTED。等剩余 worker 自行退出……"
wait
find "$OUT_DIR" -name '*.tmp' -delete 2>/dev/null   # 清理被 kill 的 worker 留下的半截临时文件
nf=$(find "$OUT_DIR" -name '*.fail' 2>/dev/null | wc -l)
echo "产物：$OUT_DIR"
if [ "$nf" -gt 0 ]; then
    echo "注意：有 $nf 个失败标记（*.fail），查看日志确认原因后，删掉它们再跑本命令即可补图。"
fi
