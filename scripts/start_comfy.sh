#!/usr/bin/env bash
# 在昇腾 910B 上按需动态占用 N 张空闲卡，各起一个 ComfyUI 实例，供批量出图并行使用。
#
# 默认 N=2：每次启动都重新读 npu-smi，按 HBM 已用量从小到大挑最空的 2 张，
# 已用超过 SKIP_IF_USED_MB 的卡直接跳过（避免压到别人的作业）。
#
# 用法：
#   bash scripts/start_comfy.sh                 # 动态挑 2 张最空的卡
#   N=3 bash scripts/start_comfy.sh             # 挑 3 张
#   CARDS="1 4" bash scripts/start_comfy.sh     # 指定卡号，跳过自动挑选
#   bash scripts/start_comfy.sh status          # 每卡 HBM + 实例是否响应
#   bash scripts/start_comfy.sh stop            # 停掉自己起的实例
#
# 约定：卡 i 用端口 8188+i，日志 logs/comfy_i.log，PID 记 logs/comfy_i.pid，
# 实际选中的卡号写到 logs/active_cards（run_batch.sh 读它决定分片数）。

set -u

N="${N:-2}"
CARDS="${CARDS:-auto}"
COMFY_DIR="${COMFY_DIR:-$HOME/gaoang/apps/ComfyUI}"
LOG_DIR="${LOG_DIR:-$HOME/gaoang/logs}"
PORT_BASE="${PORT_BASE:-8188}"
SKIP_IF_USED_MB="${SKIP_IF_USED_MB:-8000}"
ACTION="${1:-start}"

mkdir -p "$LOG_DIR"

# 取某张卡的 HBM 已用量（MB）。优先用内存子表，读不到再退回主表解析。
# 注意：主表里芯片行第一列是 chip id（恒为 0），NPU id 只出现在上一行的名称行，
# 所以必须“名称行记住 id → 下一行取值”，不能直接按列匹配。
hbm_used() {
    local card="$1" v
    v=$(npu-smi info -t memory -i "$card" 2>/dev/null \
        | awk -F: '/HBM/ && /[Uu]sage/ && /MB/ {gsub(/[^0-9]/, "", $2); if ($2 != "") {print $2 + 0; exit}}')
    if [ -n "$v" ]; then
        printf '%s\n' "$v"
        return
    fi
    npu-smi info 2>/dev/null | awk -F'|' -v id="$card" '
        $2 ~ /^ *[0-9]+ +910/ { match($2, /^ *[0-9]+/); cur = substr($2, RSTART, RLENGTH) + 0; next }
        $4 ~ /65536/ && cur == id {
            s = $4
            gsub(/\//, " / ", s)
            gsub(/ +/, " ", s)
            n = split(s, a, " ")
            for (i = 1; i <= n; i++) if (a[i] == "/" && a[i+1] == "65536") { print a[i-1]; exit }
        }'
}

port_of() { echo $((PORT_BASE + $1)); }

# 动态挑卡：按已用 HBM 升序，取前 N 张仍未超过阈值的卡
pick_cards() {
    local n="$1" c u
    for c in 0 1 2 3 4 5 6 7; do
        u=$(hbm_used "$c")
        [ -z "$u" ] && continue
        [ "$u" -le "$SKIP_IF_USED_MB" ] && echo "$u $c"
    done | sort -n | head -n "$n" | awk '{print $2}'
}

resolve_cards() {
    local c
    if [ "$CARDS" = "auto" ]; then
        echo "== 动态挑卡（阈值 ${SKIP_IF_USED_MB}MB，取最空的 ${N} 张）==" >&2
        for c in 0 1 2 3 4 5 6 7; do
            printf '  卡%s HBM已用 %sMB\n' "$c" "$(hbm_used "$c")" >&2
        done
        pick_cards "$N"
    else
        for c in $CARDS; do echo "$c"; done
    fi
}

start_one() {
    local card="$1" port used
    port=$(port_of "$card")
    used=$(hbm_used "$card")

    if curl -s --max-time 2 "http://127.0.0.1:$port/system_stats" >/dev/null 2>&1; then
        echo "  [卡$card] 端口 $port 已有 ComfyUI 在跑，跳过"
        return
    fi

    (
        cd "$COMFY_DIR" || exit 1
        ASCEND_RT_VISIBLE_DEVICES="$card" \
        PYTORCH_NPU_ALLOC_CONF=expandable_segments:True \
        nohup python main.py --listen 0.0.0.0 --port "$port" \
            --disable-xformers --preview-method none \
            > "$LOG_DIR/comfy_$card.log" 2>&1 &
        echo $! > "$LOG_DIR/comfy_$card.pid"
    )
    echo "  [卡$card] 已用 ${used:-?}MB，启动中 -> http://127.0.0.1:$port（日志 logs/comfy_$card.log）"
}

case "$ACTION" in
    start)
        SELECTED=$(resolve_cards)
        if [ -z "$SELECTED" ]; then
            echo "没有可用卡（全部已用超过 ${SKIP_IF_USED_MB}MB）。稍后再试，或临时放宽 SKIP_IF_USED_MB。"
            exit 1
        fi
        echo "$SELECTED" > "$LOG_DIR/active_cards"
        echo "== 本次占用 =="
        for card in $SELECTED; do echo "  卡$card -> 端口 $(port_of "$card")"; done
        echo "== 逐卡启动 =="
        for card in $SELECTED; do start_one "$card"; done

        echo "== 等待 30s 后健康检查 =="
        sleep 30
        ok=""
        for card in $SELECTED; do
            if curl -s --max-time 3 "http://127.0.0.1:$(port_of "$card")/system_stats" >/dev/null 2>&1; then
                echo "  卡$card 端口 $(port_of "$card") 就绪"
                ok="$ok $card"
            else
                echo "  卡$card 端口 $(port_of "$card") 未就绪，看 logs/comfy_$card.log"
            fi
        done
        ok=$(echo "$ok" | xargs)
        if [ -z "$ok" ]; then
            echo "没有实例就绪，先排错再跑批量。"
            exit 1
        fi
        echo "$ok" | tr ' ' '\n' > "$LOG_DIR/active_cards"
        echo
        echo "接着跑批量（自动按 $(echo "$ok" | wc -w) 个实例分片）："
        echo "  bash scripts/run_batch.sh"
        ;;
    stop)
        for card in $(cat "$LOG_DIR/active_cards" 2>/dev/null); do
            pid_file="$LOG_DIR/comfy_$card.pid"
            if [ -f "$pid_file" ]; then
                pid=$(cat "$pid_file")
                kill "$pid" 2>/dev/null && echo "  卡$card 已停（pid $pid）" || echo "  卡$card pid $pid 已不存在"
                rm -f "$pid_file"
            else
                echo "  卡$card 无 pid 文件，手动查：ps -ef | grep 'main.py.*--port $(port_of "$card")'"
            fi
        done
        rm -f "$LOG_DIR/active_cards"
        ;;
    status)
        for card in $(cat "$LOG_DIR/active_cards" 2>/dev/null || echo ""); do
            printf '卡%s 端口%s HBM已用%sMB  ' "$card" "$(port_of "$card")" "$(hbm_used "$card")"
            if curl -s --max-time 2 "http://127.0.0.1:$(port_of "$card")/system_stats" >/dev/null 2>&1; then
                echo "ComfyUI 在跑"
            else
                echo "ComfyUI 未响应"
            fi
        done
        echo "-- 全部卡当前占用 --"
        for c in 0 1 2 3 4 5 6 7; do printf '  卡%s %sMB\n' "$c" "$(hbm_used "$c")"; done
        ;;
    *)
        echo "用法：bash scripts/start_comfy.sh [start|stop|status]"
        exit 1
        ;;
esac
