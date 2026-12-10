# -*- coding: utf-8 -*-
"""读取仓库里的 scripts/env.local.sh，把服务器路径注入环境变量。

Python 脚本不能直接 source bash 文件，这里只解析 `export KEY=VALUE` 这种最简形式，
支持 $VAR / ${VAR} 展开（最多迭代 6 层），够 env.local.sh 用。
"""

import os
from pathlib import Path


def load_env_local():
    path = Path(__file__).resolve().parent / "env.local.sh"
    if not path.exists():
        return {}
    raw = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line.startswith("export ") or "=" not in line:
            continue
        key, _, value = line[len("export "):].partition("=")
        raw[key.strip()] = value.strip().strip('"').strip("'")

    resolved = {}

    def expand(text, depth=0):
        if depth > 6 or "$" not in text:
            return text
        out = text
        for key, value in list(resolved.items()) + list(raw.items()):
            out = out.replace("${%s}" % key, value).replace("$" + key, value)
        return expand(out, depth + 1) if out != text else out

    for key, value in raw.items():
        resolved[key] = expand(value)
    for key, value in resolved.items():
        os.environ.setdefault(key, value)
    return resolved


def data_root():
    """服务器个人数据盘根目录（真实路径，勿改回 home；根分区只剩 7G）。"""
    return os.environ.get("DATA_ROOT") or "/data_1/shixi/shixi_gaoang"


def default_model():
    return os.environ.get("MODEL") or os.environ.get("MODEL_DIR") \
        or data_root() + "/models/Qwen-Image-2.1-Turbo"


def base_model():
    """原版 Qwen-Image-2.1（非加速）权重目录；可用 $MODEL_BASE 覆盖。"""
    return os.environ.get("MODEL_BASE") or data_root() + "/models/Qwen-Image-2.1"
