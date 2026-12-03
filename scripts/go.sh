#!/usr/bin/env bash
# 一键跑：在独立 tmux 会话里「动态挑 2 张卡 → 分片出图 → 汇总统计」。
# 断线、关窗口、SSH 掉线都不影响；重新执行同一条命令即回到会话。
#
# 用法：
#   bash scripts/go.sh                  # A/B/C 全量 4500 张（每类 1500）
#   bash scripts/go.sh --mini           # 小批量验收：每类 110 张（写到 <OUT_DIR>_mini）
#   bash scripts/go.sh --small          # 小批量预览：每类 20 张（写到 <OUT_DIR>_smoke）
#   bash scripts/go.sh --count 100      # 每类 100 张（写到 <OUT_DIR>_n100）
#   bash scripts/go.sh --task A         # 只跑任务 A（参数原样传给 gen_images.py）
#   bash scripts/go.sh --seed-salt 2    # 质检淘汰后补图，换种子重出
#   SESSION=myrun bash scripts/go.sh    # 换会话名
#
# tmux 用独立 socket（-L gaoang），不与同账号其他实习生的会话撞名。

set -u

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# 服务器专属路径（不入库）
if [ -f "$REPO_DIR/scripts/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$REPO_DIR/scripts/env.local.sh"
fi
LOG_DIR="${LOG_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/logs}"
MODEL="${MODEL:-${MODEL_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/models/Qwen-Image-2.1-Turbo}}"
OUT_DIR="${OUT_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/outputs/dataset_v3}"
SESSION="${SESSION:-gaoang_gen}"
SOCKET="${SOCKET:-gaoang}"
RUNNER="$LOG_DIR/_go_runner.sh"
# 挑卡阈值：空闲卡 HBM 基线约 12.4~13 GB（驱动 + 常驻），2K 渲染峰值约 52 GB，
# 所以只挡"明显有别人大任务"的卡（>14 GB）；剩余不足 53 GB 时 run_batch 会自动加 --vae-tiling。
SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-14000}"
N="${N:-2}"
CARDS="${CARDS:-auto}"

mkdir -p "$LOG_DIR"

if ! command -v tmux >/dev/null 2>&1; then
    echo "没有 tmux。二选一："
    echo "  conda install -y -c conda-forge tmux     # 装在自己环境里"
    echo "  或找运维装系统包（不要自己 yum/apt 动全局）"
    exit 1
fi

if [ ! -f "$MODEL/model_index.json" ]; then
    echo "模型目录不对：$MODEL"
    echo "需要 diffusers 目录格式（含 model_index.json），不是 ComfyUI 单文件。"
    echo "先跑：bash scripts/bootstrap.sh"
    exit 1
fi

if tmux -L "$SOCKET" has-session -t "$SESSION" 2>/dev/null; then
    echo "会话 $SESSION 已存在，直接接回去。"
else
    cat > "$RUNNER" <<EOF
#!/usr/bin/env bash
cd "$REPO_DIR" || exit 1
# tmux 服务器会沿用旧的环境，命令行传进来的变量到不了这里，必须显式写进 runner。
export SKIP_IF_USED_MB="$SKIP_IF_USED_MB"
export N="$N"
export CARDS="$CARDS"
export OUT_DIR="$OUT_DIR"
export LOG_DIR="$LOG_DIR"
echo "[$(date '+%F %T')] 开始批量（动态挑卡，阈值 \${SKIP_IF_USED_MB}MB）"
WAIT=1 bash scripts/run_batch.sh $*
echo
echo "[$(date '+%F %T')] 全部结束。全量产物：$OUT_DIR（小批量在 $OUT_DIR _smoke / _mini / _nN 后缀目录）"
echo "可以 Ctrl-b d 离开，用 bash scripts/go.sh 再回来。"
exec bash
EOF
    chmod +x "$RUNNER"
    tmux -L "$SOCKET" new-session -d -s "$SESSION" -c "$REPO_DIR" "bash '$RUNNER'"
    echo "已在 tmux（socket: $SOCKET，会话: $SESSION）里启动。"
fi

if [ -n "${TMUX:-}" ]; then
    tmux -L "$SOCKET" switch-client -t "$SESSION"
else
    tmux -L "$SOCKET" attach -t "$SESSION"
fi
