#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Qwen-Image-2.1-Turbo 批量出图（diffusers + torch_npu，不依赖 ComfyUI）

先验证一张：
    python scripts/verify_one.py --model ~/gaoang/models/Qwen-Image-2.1-Turbo

看计划（不跑模型）：
    python scripts/gen_images.py --dry-run

正式跑（一卡一个进程，由 run_batch.sh 分配卡）：
    ASCEND_RT_VISIBLE_DEVICES=4 python scripts/gen_images.py --num-shards 2 --shard 0

设计约束：
- 只下 diffusers 目录格式的权重（Qwen/Qwen-Image-2.1-Turbo），不是 ComfyUI 单文件；
- bf16，不走 int8/fp16；
- 8 步调度烘焙在权重里，默认不传步数；确需覆盖才用 --steps；
- CFG=1（Turbo 原路径），负向提示词无效，排除项只能写进正向描述。
"""

import argparse
import csv
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env_local import default_model, default_out, load_env_local  # noqa: E402
from npu_patches import apply_npu_patches  # noqa: E402

load_env_local()

# ---------------------------------------------------------------- 组合变量

# 5 个机位：高度/俯角/路面走向不同，用来制造构图差异（换种子不会带来这个）。
# 任务 A 目标是两轮车，飞太高只剩十几个像素，压在 80~150m；任务 B 是大目标，可到 180m。
CAMERAS = {
    "A": [
        "无人机航拍照片，约80米高度，正俯视90°，路面纵向贯穿画面，柏油路面颗粒与车道线纹理清晰，两轮车在画面中约占宽度 3%~5%",
        "无人机航拍照片，约100米高度，45°斜俯视，等效24mm广角，路面自画面左下方斜向延伸至右上方，两轮车在画面中约占宽度 2%~4%",
        "无人机航拍照片，约120米高度，45°斜俯视，等效24mm广角，路面纵向延伸至画面上方并消失在远端，两轮车在画面中约占宽度 2%~3%",
        "无人机航拍照片，约150米高度，30°低斜视，路面自画面右下方斜向延伸至左上方，透视压缩明显，两轮车在画面中约占宽度 1.5%~2.5%",
        "无人机航拍照片，约100米高度，60°陡斜视，等效24mm广角，路面横向贯穿画面，车辆投影方向一致，两轮车在画面中约占宽度 3%~5%",
    ],
    "B": [
        "无人机航拍照片，约120米高度，45°斜俯视，等效24mm广角，路面纵向延伸至画面上方并消失在远端，作业区在画面中约占宽度 25%~40%",
        "无人机航拍照片，约150米高度，30°低斜视，等效24mm广角，路面自画面左下方斜向延伸至右上方，作业区在画面中约占宽度 20%~30%",
        "无人机航拍照片，约100米高度，正俯视90°，路面纵向贯穿画面，锥桶与车辆的空间关系清晰，作业区在画面中约占宽度 30%~45%",
        "无人机航拍照片，约180米高度，30°低斜视，路面自画面右下方斜向延伸至左上方，透视压缩明显，作业区在画面中约占宽度 15%~25%",
        "无人机航拍照片，约120米高度，60°陡斜视，等效24mm广角，路面横向贯穿画面，作业区在画面中约占宽度 25%~35%",
    ],
}

DAY_LIGHTS = [
    "晴天正午顶光，阴影短而硬",
    "阴天散射光，阴影柔和、整体对比度偏低",
    "小雨后湿路面，路面有镜面反光与积水痕迹",
    "薄雾清晨，远景轻微雾化、对比度降低",
]

NIGHT_LIGHTS = [
    "夜间路灯照明，路面呈暖黄色光斑，车灯拖出短光带",
    "夜间雨后湿路面，灯光在路面拉出长条倒影",
    "夜间施工照明车提供局部强光，作业区外暗部较深",
    "深夜低照度环境，画面整体偏暗、暗部细节较少",
]

STYLE = (
    "真实航拍实拍质感，非CG渲染、非游戏画面，中国大陆道路靠右通行，"
    "车辆沿车道驶向远处，画面为纯净的实拍摄影画面，四个边角自然衔接路侧环境，"
    "画面元素简洁，只包含路面、车辆、护栏、绿化带等必要物体"
)

GROUP_LABEL = {"pos": "违规/施工（正样本）", "hardneg": "难负样本", "neg": "普通负样本"}
GROUP_ORDER = {"pos": 0, "hardneg": 1, "neg": 2}


# ---------------------------------------------------------------- 计划展开

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def load_scenes(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("scene_id"):
                rows.append(row)
    return rows


def build_plan(scenes, task=None):
    """每个场景 10 张 = 5 机位 × 2 光照；同组相邻场景轮换光照，保证 4 种天气都覆盖。"""
    by_task = {}
    for row in scenes:
        if task and row["task"] != task:
            continue
        by_task.setdefault(row["task"], []).append(row)

    plan = []
    for task_name in sorted(by_task):
        rows = sorted(by_task[task_name], key=lambda r: (GROUP_ORDER[r["group"]], r["scene_id"]))
        cameras = CAMERAS.get(task_name, CAMERAS["A"])
        counters = {}
        for i, row in enumerate(rows):
            pool = row.get("pool", "day").strip() or "day"
            lights = NIGHT_LIGHTS if pool == "night" else DAY_LIGHTS
            pair = lights[:2] if i % 2 == 0 else lights[2:]
            for cam_idx, cam in enumerate(cameras, 1):
                for light_idx, light in enumerate(pair, 1):
                    counters[row["group"]] = counters.get(row["group"], 0) + 1
                    item_id = f'{task_name}_{row["group"]}_{counters[row["group"]]:03d}'
                    plan.append({
                        "id": item_id,
                        "task": task_name,
                        "group": row["group"],
                        "label": GROUP_LABEL[row["group"]],
                        "is_violation": row["group"] == "pos",
                        "scene_id": row["scene_id"],
                        "note": row.get("note", ""),
                        "pool": pool,
                        "camera": cam_idx,
                        "light": light_idx,
                        "seed": _seed_of(row["scene_id"], cam_idx, light_idx),
                        "prompt": f'{cam}，{row["prompt_body"]}，{light}，{STYLE}',
                    })
    return plan


# ---------------------------------------------------------------- 模型

def load_pipeline(model_dir, device, dtype_name, vae_tiling, offload):
    import torch
    try:  # 让 torch 认识 npu 设备
        import torch_npu  # noqa: F401
    except ImportError:
        if device.startswith("npu"):
            sys.exit("当前 python 没有 torch_npu，无法用 NPU。先跑 scripts/bootstrap.sh --check")

    dtype = {"bf16": torch.bfloat16, "fp16": torch.float16}[dtype_name]

    try:
        from diffusers import QwenImage21Pipeline
    except ImportError as exc:
        sys.exit(f"diffusers 里没有 QwenImage21Pipeline（{exc}）。需要源码版：\n"
                 "  pip install git+https://github.com/huggingface/diffusers.git")

    try:  # 新版 diffusers 用 dtype，旧版用 torch_dtype
        pipe = QwenImage21Pipeline.from_pretrained(model_dir, dtype=dtype)
    except TypeError:
        pipe = QwenImage21Pipeline.from_pretrained(model_dir, torch_dtype=dtype)
    pipe = pipe.to(device)
    apply_npu_patches(pipe)
    pipe.set_progress_bar_config(disable=True)
    if vae_tiling:
        try:
            pipe.vae.enable_tiling()
            print("已开启 VAE tiling")
        except Exception as exc:
            print(f"VAE tiling 开启失败，忽略：{exc}")
    if offload:
        try:
            pipe.enable_model_cpu_offload()
            print("已开启 CPU offload（更省显存，更慢）")
        except Exception as exc:
            print(f"CPU offload 不可用，忽略：{exc}")
    return pipe, torch


def call_kwargs(pipe, args):
    """只传 pipeline 真正认识的参数，避免不同 diffusers 版本签名不一致直接报错。"""
    import inspect
    params = set(inspect.signature(pipe.__call__).parameters)
    extra = {}
    if "use_kv_cache" in params:
        extra["use_kv_cache"] = True
    if args.steps and "num_inference_steps" in params:
        extra["num_inference_steps"] = args.steps
    if args.cfg is not None and "guidance_scale" in params:
        extra["guidance_scale"] = args.cfg
    return extra


def generate(pipe, torch, item, args):
    generator = torch.Generator(device="cpu").manual_seed(item["seed"])
    out = pipe(
        prompt=item["prompt"],
        width=args.width,
        height=args.height,
        generator=generator,
        **call_kwargs(pipe, args),
    )
    return out.images[0]


# ---------------------------------------------------------------- 主流程

def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Qwen-Image-2.1-Turbo 批量出图（diffusers）")
    ap.add_argument("--model", default=default_model())
    ap.add_argument("--scenes", default=str(here.parent / "prompts" / "scenes.csv"))
    ap.add_argument("--out", default=default_out())
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--dtype", choices=["bf16", "fp16"], default="bf16")
    ap.add_argument("--width", type=int, default=2400)
    ap.add_argument("--height", type=int, default=1792)
    ap.add_argument("--task", choices=["A", "B"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--steps", type=int, default=None, help="默认用权重内置的 8 步调度，别乱改")
    ap.add_argument("--cfg", type=float, default=None, help="默认 1；调高才可能让负向提示词生效")
    ap.add_argument("--vae-tiling", action="store_true", help="强制开启（3MP 以上默认已开）")
    ap.add_argument("--no-vae-tiling", action="store_true", help="关闭，通常只在排错时用")
    ap.add_argument("--offload", action="store_true", help="显存吃紧时开，速度明显变慢")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--audit", nargs="+", metavar="META_JSONL")
    args = ap.parse_args()

    if args.audit:
        audit([Path(p) for p in args.audit])
        return

    for name, value in (("width", args.width), ("height", args.height)):
        if value % 32 != 0:
            sys.exit(f"{name}={value} 不是 32 的倍数；Qwen 的 VAE 是 16 倍压缩，官方预设都是 32 的倍数")

    plan = build_plan(load_scenes(Path(args.scenes)), args.task)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [item for i, item in enumerate(plan) if i % args.num_shards == args.shard]

    out_root = Path(args.out).expanduser()
    out_root.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        plan_csv = out_root / f"plan{'_' + args.task if args.task else ''}.csv"
        with open(plan_csv, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "task", "group", "label", "is_violation",
                                                   "scene_id", "pool", "camera", "light", "seed", "prompt"])
            writer.writeheader()
            for item in plan:
                writer.writerow({k: item[k] for k in writer.fieldnames})
        counts = {}
        for item in plan:
            counts[item["group"]] = counts.get(item["group"], 0) + 1
        print(f"计划 {len(plan)} 张，分组：{counts}")
        print(f"已写出 {plan_csv}")
        print(f"示例（{plan[0]['id']}）：\n{plan[0]['prompt']}")
        return

    if not Path(args.model).expanduser().is_dir():
        sys.exit(f"模型目录不存在：{args.model}（需要 diffusers 目录格式，不是单文件 safetensors）")

    suffix = "" if args.num_shards == 1 else f"_shard{args.shard}"
    meta_path = out_root / f"metadata{suffix}.jsonl"
    done = set()
    if meta_path.exists():
        for line in meta_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    done.add(json.loads(line)["id"])
                except (KeyError, json.JSONDecodeError):
                    pass
        print(f"续跑：已完成 {len(done)} 张，跳过")

    pipe, torch = load_pipeline(args.model, args.device, args.dtype, args.vae_tiling, args.offload)
    # 4.3MP 解码的激活值远超采样阶段，默认开 tiling，否则必 OOM
    if not args.no_vae_tiling and args.width * args.height >= 3_000_000:
        try:
            pipe.vae.enable_tiling()
            print("已开启 VAE tiling（4.3MP 解码必需）")
        except Exception as exc:
            print(f"VAE tiling 开启失败，忽略：{exc}")

    ok = fail = 0
    started_all = time.time()
    for idx, item in enumerate(plan, 1):
        if item["id"] in done:
            continue
        dest_dir = out_root / item["task"] / item["group"]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f'{item["id"]}_s{item["seed"]}.png'
        if dest.exists():
            ok += 1
            continue

        t0 = time.time()
        try:
            image = generate(pipe, torch, item, args)
            image.save(dest)
        except Exception as exc:
            fail += 1
            msg = f"{type(exc).__name__}: {exc}"
            with open(out_root / f"failed{suffix}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({**item, "error": msg}, ensure_ascii=False) + "\n")
            print(f'  [{item["id"]}] 失败：{msg}', flush=True)
            continue

        elapsed = round(time.time() - t0, 1)
        record = {
            "id": item["id"], "task": item["task"], "group": item["group"],
            "label": item["label"], "is_violation": item["is_violation"],
            "scene_id": item["scene_id"], "note": item["note"], "pool": item["pool"],
            "camera": item["camera"], "light": item["light"], "seed": item["seed"],
            "prompt": item["prompt"], "width": args.width, "height": args.height,
            "steps": args.steps, "cfg": args.cfg if args.cfg is not None else 1,
            "model": "Qwen-Image-2.1-Turbo", "dtype": args.dtype, "device": args.device,
            "image": str(dest.relative_to(out_root)).replace("\\", "/"),
            "elapsed_s": elapsed, "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        with open(meta_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        ok += 1
        avg = (time.time() - started_all) / max(ok, 1)
        eta = avg * (len(plan) - idx)
        print(f'[{idx}/{len(plan)}] {item["id"]} {elapsed}s 平均{avg:.1f}s 预计剩余{eta/60:.0f}min -> {dest.name}',
              flush=True)

    print(f"本轮结束：成功 {ok} 张，失败 {fail} 张。元数据 {meta_path}")


def audit(meta_paths):
    """按分组统计产出，检查文件是否存在、尺寸是否一致。"""
    records = []
    for meta_path in meta_paths:
        records += [json.loads(line) for line in meta_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    root = meta_paths[0].parent
    counts, missing, broken, sizes = {}, [], [], {}
    try:
        from PIL import Image
    except ImportError:
        Image = None
    for rec in records:
        key = f'{rec["task"]}/{rec["group"]}'
        counts[key] = counts.get(key, 0) + 1
        path = root / rec["image"]
        if not path.exists():
            missing.append(rec["image"])
            continue
        if Image:
            try:
                with Image.open(path) as im:
                    sizes[im.size] = sizes.get(im.size, 0) + 1
            except Exception:
                broken.append(rec["image"])
    for key in sorted(counts):
        target = 130 if key.endswith("/pos") else 50 if key.endswith("/hardneg") else 20
        print(f"{key}: {counts[key]}/{target}")
    print(f"总记录 {len(records)} 张，缺文件 {len(missing)}，损坏 {len(broken)}")
    if missing:
        print("缺失示例：" + ", ".join(missing[:5]))
    if broken:
        print("损坏示例：" + ", ".join(broken[:5]))
    if sizes:
        print("尺寸分布：" + ", ".join(f"{w}x{h}:{n}" for (w, h), n in sorted(sizes.items())))


if __name__ == "__main__":
    main()
