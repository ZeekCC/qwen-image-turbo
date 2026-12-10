#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诊断 QwenImage21Pipeline.encode_prompt 的签名与返回结构。

--full-frame-decode 需要用 encode_prompt 预计算提示词嵌入；不同 diffusers 版本的签名与返回
元素可能不同（实测 0.41.0 返回的元组里有 None）。本脚本只加载文本编码器（跳过 DiT/VAE），
打印签名、调用结果与每个返回元素的类型/形状，用于确定正确的调用方式。

用法（服务器）：
    /data_1/shixi/shixi_gaoang/environments/qwen-npu/bin/python scripts/diag_encode_prompt.py
    可选：--model /path/to/weights --device npu:0 --prompt "测试提示词"
"""

import argparse
import inspect
import sys


def load_pipeline(model, device):
    import torch

    try:
        import torch_npu  # noqa: F401
    except ImportError:
        pass
    from diffusers import QwenImage21Pipeline

    def _from_pretrained(**extra):
        try:  # 新版 diffusers 用 dtype，旧版用 torch_dtype
            return QwenImage21Pipeline.from_pretrained(model, dtype=torch.bfloat16, **extra)
        except TypeError:
            return QwenImage21Pipeline.from_pretrained(model, torch_dtype=torch.bfloat16, **extra)

    try:
        pipe = _from_pretrained(transformer=None, vae=None)
        print("LOAD: light（只加载文本编码器）", flush=True)
    except Exception as exc:
        print(f"LOAD: light 失败（{exc}），改为完整加载", flush=True)
        pipe = _from_pretrained()
    return pipe.to(device)


def main():
    ap = argparse.ArgumentParser(description="打印 encode_prompt 的签名与返回结构")
    ap.add_argument("--model", default="/data_1/shixi/shixi_gaoang/models/Qwen-Image-2.1-Turbo")
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--prompt", default="测试提示词")
    args = ap.parse_args()

    pipe = load_pipeline(args.model, args.device)

    fn = pipe.encode_prompt
    print("SIGNATURE:", inspect.signature(fn), flush=True)

    out = None
    for kwargs in ({"device": args.device, "num_images_per_prompt": 1},
                   {"device": args.device},
                   {}):
        try:
            out = fn(args.prompt, **kwargs)
            print("CALL OK with", kwargs, flush=True)
            break
        except TypeError as exc:
            print("CALL FAILED with", kwargs, "->", exc, flush=True)

    if out is None:
        sys.exit("所有调用方式都失败，见上面的 CALL FAILED")

    seq = out if isinstance(out, (tuple, list)) else [out]
    print("RETURN TYPE:", type(out).__name__, "LEN:", len(seq), flush=True)
    for i, item in enumerate(seq):
        print(f"  [{i}] {type(item).__name__} shape={getattr(item, 'shape', None)} "
              f"dtype={getattr(item, 'dtype', None)}", flush=True)


if __name__ == "__main__":
    main()
