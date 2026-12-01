#!/usr/bin/env bash
# 公共函数：读 NPU 占用、动态挑卡。被 run_batch.sh 与 go.sh source。

# 取某张卡的 HBM 已用量（MB）。优先读内存子表，读不到再退回主表解析。
# 注意：主表芯片行第一列是 chip id（恒为 0），NPU id 只在上一行名称行，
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

# 按已用 HBM 升序取最空的 n 张卡；超过阈值的跳过
pick_cards() {
    local n="$1" limit="${2:-8000}" c u
    for c in 0 1 2 3 4 5 6 7; do
        u=$(hbm_used "$c")
        [ -z "$u" ] && continue
        [ "$u" -le "$limit" ] && echo "$u $c"
    done | sort -n | head -n "$n" | awk '{print $2}'
}

# 打印所有卡当前占用，便于排查
show_cards() {
    local c
    for c in 0 1 2 3 4 5 6 7; do
        printf '  卡%s %sMB\n' "$c" "$(hbm_used "$c")"
    done
}
