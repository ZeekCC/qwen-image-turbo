#!/usr/bin/env bash
# 停掉当前这批出图，只跑指定一类（默认 C）。
#
#   bash scripts/stop_and_run_task.sh C                    # 停当前 → 清残留 → 只跑 C（1500 张）
#   TASK_COUNT=110 bash scripts/stop_and_run_task.sh C     # 只跑 C 的 110 张试验（写到 <OUT_DIR>_n110）
#   CARDS="4 6" bash scripts/stop_and_run_task.sh C        # 指定卡
#
# 三个关键点：
# 1. 用 TERM 停进程，不用 SIGSTOP —— 冻结进程不会释放显存，新任务照样起不来。
# 2. 只杀本仓库的 gen_images.py（按仓库路径匹配），不动同账号其他人的任务。
# 3. `--task C` 不换输出目录：C_0001…C_1500 的提示词与种子与全量计划里的 C 完全一致，
#    所以只跑完 C 之后，再跑全量会自动跳过已完成的 C，不会重出、也不会图文错配。

set -u

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=scripts/lib_npu.sh
. "$REPO_DIR/scripts/lib_npu.sh"
if [ -f "$REPO_DIR/scripts/env.local.sh" ]; then
    # shellcheck disable=SC1091
    . "$REPO_DIR/scripts/env.local.sh"
fi

TASK="${1:-C}"
case "$TASK" in
    A|B|C) ;;
    *) echo "用法：bash scripts/stop_and_run_task.sh [A|B|C]"; exit 1 ;;
esac

OUT_DIR="${OUT_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/outputs/dataset_v3}"
PATTERN="$REPO_DIR/scripts/gen_images.py"

echo "== 1. 当前出图进程 =="
ps -ef | grep "[g]en_images.py" || echo "  （无）"
echo

echo "== 2. 停止本仓库的出图进程 =="
if pkill -f "$PATTERN"; then
    echo "  已发送 TERM"
else
    echo "  没有需要停的进程"
fi
for _ in 1 2 3 4 5 6 7 8 9 10; do
    pgrep -f "$PATTERN" >/dev/null || break
    sleep 1
done
if pgrep -f "$PATTERN" >/dev/null; then
    echo "  10 秒没退，强制结束"
    pkill -9 -f "$PATTERN" || true
    sleep 1
fi
pgrep -f "$PATTERN" >/dev/null && echo "  警告：仍有进程残留，先手动处理再继续" || echo "  已全部停止"
echo

echo "== 3. 清理被杀断时写了一半的 PNG =="
python - "$OUT_DIR" <<'PY'
import sys
from pathlib import Path

from PIL import Image

root = Path(sys.argv[1])
pngs = sorted(root.glob("[ABC]/*.png"))
bad = []
for p in pngs:
    try:
        with Image.open(p) as im:
            im.verify()
    except Exception:
        bad.append(p)
for p in bad:
    p.unlink()
print(f"  检查 {len(pngs)} 张，删除损坏 {len(bad)} 张")
if bad:
    print("  示例：" + "，".join(p.name for p in bad[:5]))
PY
echo

echo "== 4. 各任务已完成张数（$OUT_DIR）=="
for t in A B C; do
    printf '  %s: %s\n' "$t" "$(ls "$OUT_DIR/$t"/*.png 2>/dev/null | wc -l)"
done
echo

ARGS="--task $TASK"
if [ -n "${TASK_COUNT:-}" ]; then
    # --count 会改变计划（每类前 N 个 id 的提示词与全量不同），
    # gen_images.py 会自动写到 <OUT_DIR>_nN，避免和全量混写。
    ARGS="$ARGS --count $TASK_COUNT"
    echo "注意：TASK_COUNT=$TASK_COUNT，本次产物会写到 ${OUT_DIR}_n${TASK_COUNT}"
    echo
fi

SESSION="${SESSION:-gaoang_${TASK}}"

echo "== 5. 只跑任务 $TASK =="
echo "  会话：$SESSION（离开用 Ctrl-b d，关窗口不影响）"
echo "  进度：tail -f ${LOG_DIR:-${DATA_ROOT:-/data_1/shixi/shixi_gaoang}/logs}/gen_*.log"
echo "  回来：tmux -L gaoang attach -t $SESSION"
echo
echo "全部跑完之后，再执行一次 bash scripts/go.sh 即把 A/B 补上（C 会自动跳过）。"
echo "----------------------------------------------------------------------"

SESSION="$SESSION" bash "$REPO_DIR/scripts/go.sh" $ARGS
