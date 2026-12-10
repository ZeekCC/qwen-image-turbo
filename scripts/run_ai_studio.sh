#!/usr/bin/env bash
# AI Studio 五类无人机文生图动态多卡 supervisor（turbo / base 两个变体共用）。
#
# 工作方式：
#   1. 从 gen_ai_studio.py --dry-run 解析计划总数、每类张数、输出目录、变体、模型路径与日志标签；
#   2. 从候选卡（0,1,2,3,5,7；卡 4、6 禁用）里挑 N 张当前最空的卡（默认 2），
#      每卡启动一个 --dynamic worker（队列认领：.png 跳过、.lck 原子认领、.fail 标记失败）；
#   3. 轮询收割：worker 异常退出（含连续 OOM 退出码 42）→ 立刻挑一张当前最空的卡补上；
#   4. 全部计划文件完成后退出；worker 全灭但计划未完时清残余锁/失败标记开新一轮
#      （最多 MAX_ROUNDS 轮，防止确定性错误死循环）。
#
# 用法：
#   bash scripts/run_ai_studio.sh --small              # turbo 小批量：每类 10 张 → data_ai_studio_n10/
#   bash scripts/run_ai_studio.sh                      # turbo 全量：按 JSON 的 count，共 1900 张
#   bash scripts/run_ai_studio.sh --task water_oil     # 只跑一类
#   N=3 bash scripts/run_ai_studio.sh                  # 用 3 张卡
#   bash scripts/run_ai_studio.sh --variant base --small   # 原版 Qwen-Image-2.1：40 步、不开 CFG
#                                                        # → data_ai_studio_base_n10/
#   MODEL_BASE=/data_1/.../models/Qwen-Image-2.1 bash scripts/run_ai_studio.sh --variant base
#   bash scripts/run_ai_studio.sh --workflow 2k --task water_oil --small
#                                                        # turbo 的 2K 下采样工作流（仅 turbo）
#                                                        # → data_ai_studio_2k_n10/，挑卡阈值自动收紧到 14GB
#
# 建议在 tmux 里跑，断线不掉（会话名唯一，别与 turbo 任务共用）：
#   tmux new -s studio 'bash scripts/run_ai_studio.sh --small; bash'
#   tmux new -s studio_base 'bash scripts/run_ai_studio.sh --variant base --small; bash'

set -u

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=scripts/lib_npu.sh
. "$REPO_DIR/scripts/lib_npu.sh"
# 命令行前缀传入的模型路径优先：env.local.sh 里是无条件 export，会把 MODEL / MODEL_DIR / MODEL_BASE 覆盖掉。
CLI_MODEL="${MODEL:-}"
CLI_MODEL_DIR="${MODEL_DIR:-}"
CLI_MODEL_BASE="${MODEL_BASE:-}"
# 服务器专属路径（不入库）：MODEL / LOG_DIR 等
if [ -f "$REPO_DIR/scripts/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$REPO_DIR/scripts/env.local.sh"
fi
[ -n "$CLI_MODEL" ] && export MODEL="$CLI_MODEL"
[ -n "$CLI_MODEL_DIR" ] && export MODEL_DIR="$CLI_MODEL_DIR"
[ -n "$CLI_MODEL_BASE" ] && export MODEL_BASE="$CLI_MODEL_BASE"

N="${N:-2}"
MAX_ROUNDS="${MAX_ROUNDS:-8}"
# 挑卡阈值（默认按工作流在解析计划后确定）：
#   native1088（1920×1088，约 2.1MP）峰值明显低于 2K，放宽到 26GB——别人占用不超过 26GB 的卡也允许使用
#   （空闲卡基线约 12.4~13GB）；worker 内部不预开 VAE tiling（接缝不可接受），OOM 清缓存重试一次。
#   2k（2752×1536，约 4.2MP）峰值约 52GB，沿用 run_v3.sh 的 14GB：只挡明显有别人大任务的卡，
#   worker 内部还有「加载前空闲 < 46GB 预开 tiling」与「OOM 开 tiling 重试」兜底。
# base 开 CFG（--true-cfg-scale>1）时显存翻倍，需要手动收紧：SKIP_IF_USED_MB=13000 bash scripts/run_ai_studio.sh ...
CLI_SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-}"
SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-26000}"
DATA_ROOT="${DATA_ROOT:-/data_1/shixi/shixi_gaoang}"
LOG_DIR="${LOG_DIR:-$DATA_ROOT/logs}"
# 每个 worker 各自往宿主内存里装一份权重（约 30 GB），同时加载容易把宿主内存打满被 OOM 杀掉，
# 所以加间隔错峰启动；宿主可用内存低于 RAM_MIN_GB 时先不启新 worker。
LAUNCH_GAP="${LAUNCH_GAP:-45}"
RAM_MIN_GB="${RAM_MIN_GB:-36}"
# 候选卡：卡 4、6 不参与本任务
ELIGIBLE_CARDS="${ELIGIBLE_CARDS:-0 1 2 3 5 7}"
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
    echo "或在 env.local.sh 里写好 ENV_PREFIX，或显式指定：PYTHON=/path/to/python bash scripts/run_ai_studio.sh"
    exit 1
fi
echo "python: $PY_BIN"

# ---- 解析计划（dry-run 不加载模型，秒回）----
INFO=$("$PY_BIN" "$REPO_DIR/scripts/gen_ai_studio.py" --dry-run "$@") || {
    echo "计划展开失败："; printf '%s\n' "$INFO"; exit 1; }
EXPECTED=$(printf '%s\n' "$INFO" | sed -n 's/^EXPECTED=//p')
OUT_DIR=$(printf '%s\n' "$INFO" | sed -n 's/^OUT_DIR=//p')
# 变体 / 工作流 / 模型路径 / 日志标签都由 gen_ai_studio.py 按 --variant --workflow 解析，
# 脚本不再自己猜权重目录。
VARIANT=$(printf '%s\n' "$INFO" | sed -n 's/^VARIANT=//p')
WORKFLOW=$(printf '%s\n' "$INFO" | sed -n 's/^WORKFLOW=//p')
LOG_TAG=$(printf '%s\n' "$INFO" | sed -n 's/^LOG_TAG=//p')
MODEL=$(printf '%s\n' "$INFO" | sed -n 's/^MODEL=//p')
STEPS=$(printf '%s\n' "$INFO" | sed -n 's/^STEPS=//p')
TRUE_CFG=$(printf '%s\n' "$INFO" | sed -n 's/^TRUE_CFG=//p')
declare -A TASK_EXPECTED=()
while IFS='=' read -r key value; do
    [ -n "$key" ] && TASK_EXPECTED["${key#EXPECTED_}"]="$value"
done < <(printf '%s\n' "$INFO" | grep '^EXPECTED_')
if [ -z "$EXPECTED" ] || [ -z "$OUT_DIR" ] || [ -z "$MODEL" ] || [ "${#TASK_EXPECTED[@]}" -eq 0 ]; then
    echo "解析计划失败（缺少总数、输出目录、模型路径或类别数量）"; exit 1
fi
[ -z "$LOG_TAG" ] && LOG_TAG="ai_studio"
# 挑卡阈值按工作流给默认值（命令行显式传入的 SKIP_IF_USED_MB 优先）
if [ -z "$CLI_SKIP_IF_USED_MB" ]; then
    if [ "$WORKFLOW" = "2k" ]; then
        SKIP_IF_USED_MB=14000
    else
        SKIP_IF_USED_MB=26000
    fi
fi
if [ ! -f "$MODEL/model_index.json" ]; then
    echo "模型目录不对：$MODEL（需要 diffusers 目录格式，含 model_index.json）"
    echo "base 权重默认在 \$DATA_ROOT/models/Qwen-Image-2.1，可用 MODEL_BASE=... 或 --model 指定"
    exit 1
fi
echo "== 变体 ${VARIANT:-turbo}｜工作流 ${WORKFLOW:-native1088}｜steps ${STEPS:-权重烘焙调度}｜true_cfg ${TRUE_CFG:-1.0}｜模型 $MODEL =="
echo "== 计划 $EXPECTED 张 → $OUT_DIR（目标 $N 张卡，候选卡 $ELIGIBLE_CARDS，挑卡阈值 ${SKIP_IF_USED_MB}MB）=="

# 按计划里的顺序编号逐个核对 PNG，目录里的无关图片不会让未完成的计划看起来已完成。
done_count() {
    local total=0 t expected id padded
    for t in "${!TASK_EXPECTED[@]}"; do
        expected="${TASK_EXPECTED[$t]}"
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

# 挑一张当前最空、且未被我们 worker 占用的候选卡；没有返回非零
free_card() {
    local exclude="|" c u best="" bestu=999999 ram
    ram=$(host_free_gb)
    if [ -n "$ram" ] && [ "$ram" -lt "$RAM_MIN_GB" ]; then
        echo "[$(date '+%T')] 宿主可用内存 ${ram}GB < ${RAM_MIN_GB}GB，暂不启新 worker" >&2
        return 1
    fi
    for c in "${PID2CARD[@]}"; do exclude="$exclude$c|"; done
    for c in $ELIGIBLE_CARDS; do
        case "$exclude" in *"|$c|"*) continue ;; esac
        u=$(hbm_used "$c"); [ -z "$u" ] && continue
        if [ "$u" -lt "$bestu" ]; then bestu=$u; best=$c; fi
    done
    [ -n "$best" ] && [ "$bestu" -le "$SKIP_IF_USED_MB" ] && echo "$best"
}

launch() {
    local card="$1" pid log="$LOG_DIR/${LOG_TAG}_card$1.log"
    shift                      # 去掉卡号，剩下的才是给 gen_ai_studio.py 的参数
    echo -e "\n===== $(date '+%F %T') 启动 worker：卡$card，变体=${VARIANT:-turbo}，工作流=${WORKFLOW:-native1088}，python=$PY_BIN，参数=$* =====" \
        >> "$log"   # 分隔线：日志是追加的，便于区分历次运行
    # expandable_segments 减少碎片；worker 内部 OOM 时清缓存重试一次，仍 OOM 以退出码 42 换卡
    ASCEND_RT_VISIBLE_DEVICES="$card" PYTORCH_NPU_ALLOC_CONF=expandable_segments:True \
    nohup "$PY_BIN" "$REPO_DIR/scripts/gen_ai_studio.py" --dynamic \
        --model "$MODEL" --device npu:0 "$@" \
        >> "$log" 2>&1 &
    pid=$!
    PID2CARD[$pid]=$card
    echo "[$(date '+%T')] 卡$card worker 启动（pid $pid），日志 $log"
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
            echo "[$(date '+%T')] 暂无空闲候选卡（>${SKIP_IF_USED_MB}MB 视为被占）或宿主内存不足，60s 后重试（不计轮数）"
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
        echo "[$(date '+%T')] 检测到非 OOM 异常退出，30s 后补位；先看日志：tail -n 40 $LOG_DIR/${LOG_TAG}_card*.log"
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
