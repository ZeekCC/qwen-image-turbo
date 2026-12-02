#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""单图验证：在昇腾上跑通 Qwen-Image-2.1-Turbo 的第一张图，并打印耗时与显存。

    python scripts/verify_one.py
    python scripts/verify_one.py --width 1024 --height 768      # 先用小图验证链路
    python scripts/verify_one.py --model ~/gaoang/models/Qwen-Image-2.1-Turbo

这一步只验证三件事：diffusers 能加载、torch_npu 算子能跑、1920×1088 尺寸能出图。
跑通后再用 gen_images.py 批量。
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env_local import default_model, default_out, load_env_local  # noqa: E402
from npu_patches import apply_npu_patches  # noqa: E402

load_env_local()

SAMPLE_PROMPT = (
    "无人机航拍照片，约180米高度，正上方垂直俯拍，车道线近乎平行、不向远处汇聚，"
    "沥青路面颗粒与白色标线清晰，中国高速公路单向四车道加右侧应急车道，白色虚线与应急车道白色实线清晰；"
    "一辆外卖电动自行车（骑手戴头盔、后座固定一个方形保温箱）停在最外侧白色实线之外的应急车道上、"
    "紧贴波形梁护栏，车身完全位于白色实线与护栏之间，未越过白色实线进入行车道；行车道内只有正常行驶的轿车，"
    "该两轮车目标虽小但轮廓清晰可辨，约占画面宽度 1.2%~1.8%，晴天正午顶光，阴影短而硬，"
    "真实航拍实拍质感，非CG渲染、非游戏画面，中国大陆道路靠右通行，车辆沿车道驶向远处"
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=default_model())
    ap.add_argument("--prompt", default=SAMPLE_PROMPT)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1088)
    ap.add_argument("--seed", type=int, default=12345)
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--no-vae-tiling", action="store_true",
                    help="默认在 3MP 以上开启 VAE tiling；关掉会更容易 OOM")
    ap.add_argument("--out", default=str(Path(default_out()).parent / "smoke"))
    args = ap.parse_args()

    if not Path(args.model).expanduser().is_dir():
        sys.exit(f"模型目录不存在：{args.model}\n"
                 "先跑：bash scripts/bootstrap.sh（会下载 diffusers 目录格式的权重）")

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
    apply_npu_patches(pipe)
    # 4.3MP 解码的激活值远超采样阶段，不开 tiling 基本必 OOM
    if not args.no_vae_tiling and args.width * args.height >= 3_000_000:
        try:
            pipe.vae.enable_tiling()
            print("已开启 VAE tiling（4.3MP 解码必需）")
        except Exception as exc:
            print(f"VAE tiling 开启失败：{exc}")
    pipe.set_progress_bar_config(disable=True)
    if hasattr(torch, "npu"):
        torch.npu.empty_cache()
    print(f"模型加载 {time.time() - t0:.1f}s，占用 HBM "
          f"{torch.npu.memory_allocated() / 2**30:.1f} GB")

    kwargs = {}
    if args.steps:
        kwargs["num_inference_steps"] = args.steps
    import inspect
    if "use_kv_cache" in inspect.signature(pipe.__call__).parameters:
        kwargs["use_kv_cache"] = True

    t1 = time.time()
    image = pipe(prompt=args.prompt, width=args.width, height=args.height,
                 generator=torch.Generator(device="cpu").manual_seed(args.seed), **kwargs).images[0]
    out_dir = Path(args.out).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"verify_{args.width}x{args.height}.png"
    image.save(dest)

    print(f"出图 {time.time() - t1:.1f}s，尺寸 {image.size}，HBM 峰值 "
          f"{torch.npu.max_memory_allocated() / 2**30:.1f} GB")
    print(f"已保存 {dest}")
    print("跑通后即可：bash scripts/go.sh --limit 5")


if __name__ == "__main__":
    main()
