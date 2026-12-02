#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""单图验证：在昇腾上跑通 Qwen-Image-2.1-Turbo 的第一张图，并打印耗时、显存与质量指标。

    python scripts/verify_one.py
    python scripts/verify_one.py --task B                 # 换一类场景
    python scripts/verify_one.py --width 1024 --height 576  # 链路排查时先用小图

它验证四件事：diffusers 能加载、torch_npu 算子能跑、2K 渲染 + 下采样导出链路通、图不是糊的。
提示词直接来自 prompts/skeleton_data.py（和生产计划同一套），不会出现"验证用的图"和
"正式出的图"两套提示词的情况。

质量指标说明见 gen_images.qc_metrics：锐度偏低=糊，噪声占比偏高=噪点，条带能量偏高=条纹。
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from env_local import default_model, default_out, load_env_local  # noqa: E402
from gen_images import (build_plan, export_image, parse_render,  # noqa: E402
                        parse_size, qc_metrics)
from prompts import skeleton_data as SK  # noqa: E402

load_env_local()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=default_model())
    ap.add_argument("--task", choices=SK.TASKS, default="A")
    ap.add_argument("--prompt", default=None, help="默认取该任务计划里的第 1 条提示词")
    ap.add_argument("--width", type=int, default=None, help="默认按 --size 预设，16:9=2752x1536")
    ap.add_argument("--height", type=int, default=None)
    ap.add_argument("--size", default="16:9", help="渲染尺寸预设 16:9 / 4:3 / 3:2 / 1:1 或 WxH")
    ap.add_argument("--export", default="1920x1080", help="交付尺寸，none 表示不缩放")
    ap.add_argument("--seed", type=int, default=None, help="默认取计划里的种子，保证可复现")
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--vae-tiling", action="store_true")
    ap.add_argument("--out", default=str(Path(default_out()).parent / "smoke"))
    args = ap.parse_args()

    if not Path(args.model).expanduser().is_dir():
        sys.exit(f"模型目录不存在：{args.model}\n"
                 "先跑：bash scripts/bootstrap.sh（会下载 diffusers 目录格式的权重）")

    render_w, render_h = parse_render(args.size)
    if args.width:
        render_w = args.width
    if args.height:
        render_h = args.height
    if render_w % 32 or render_h % 32:
        sys.exit(f"{render_w}x{render_h} 不是 32 的倍数，VAE 会对不齐")

    item = build_plan(args.task, per_class=1)[0]
    prompt = args.prompt or item["prompt"]
    seed = args.seed if args.seed is not None else item["seed"]
    export_size = None if args.export.lower() == "none" else parse_size(args.export)

    import torch
    import torch_npu  # noqa: F401

    print(f"torch {torch.__version__} / torch_npu {torch_npu.__version__}")
    print(f"npu 可用：{torch.npu.is_available()}，设备：{torch.npu.get_device_name(0)}")

    from diffusers import QwenImage21Pipeline  # 版本不对会在这里报错

    t0 = time.time()
    try:  # 新版 diffusers 用 dtype，旧版用 torch_dtype
        pipe = QwenImage21Pipeline.from_pretrained(args.model, dtype=torch.bfloat16)
    except TypeError:
        pipe = QwenImage21Pipeline.from_pretrained(args.model, torch_dtype=torch.bfloat16)
    pipe = pipe.to("npu:0")
    pipe.set_progress_bar_config(disable=True)

    from npu_patches import apply_npu_patches
    apply_npu_patches(pipe)

    if getattr(pipe, "vae", None) is not None:
        pipe.vae.to(torch.bfloat16)  # fp16 VAE 会溢出，出条带
        if args.vae_tiling:
            try:
                pipe.vae.enable_tiling(tile_sample_min_size=1024)
                print("已开启 VAE tiling（tile=1024）")
            except Exception as exc:
                print(f"VAE tiling 开启失败，忽略：{exc}")
    print(f"模型加载 {time.time() - t0:.1f}s，占用 HBM "
          f"{torch.npu.memory_allocated() / 2**30:.1f} GB")

    kwargs = {}
    import inspect
    params = inspect.signature(pipe.__call__).parameters
    if "use_kv_cache" in params:
        kwargs["use_kv_cache"] = True
    if args.steps and "num_inference_steps" in params:
        kwargs["num_inference_steps"] = args.steps

    t1 = time.time()
    image = pipe(prompt=prompt, width=render_w, height=render_h,
                 generator=torch.Generator(device="cpu").manual_seed(seed), **kwargs).images[0]
    gen_s = time.time() - t1

    out_dir = Path(args.out).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_path = out_dir / f"verify_{args.task}_{render_w}x{render_h}_raw.png"
    image.convert("RGB").save(raw_path)

    t2 = time.time()
    final = export_image(image, export_size)
    dest = out_dir / f"verify_{args.task}_{final.size[0]}x{final.size[1]}.png"
    final.save(dest)
    export_s = time.time() - t2

    print(f"渲染 {gen_s:.1f}s（{render_w}x{render_h}），HBM 峰值 "
          f"{torch.npu.max_memory_allocated() / 2**30:.1f} GB")
    print(f"导出 {export_s:.2f}s → {final.size[0]}x{final.size[1]}")
    print(f"已保存 {dest}")
    print(f"         {raw_path}（2K 原图，可对比锐度）")

    print("\n质量指标（交付图）：")
    metrics = qc_metrics(dest)
    for key, name in (("sharp", "锐度"), ("noise", "噪声"), ("band_h", "横条"), ("band_v", "竖条")):
        print(f"  {name} {metrics[key]:.4f}")
    print("  参考：同一提示词直接出 1K 时，锐度通常低 40% 以上、条带能量高一个量级")
    print("\n跑通后即可：bash scripts/go.sh --small")


if __name__ == "__main__":
    main()
