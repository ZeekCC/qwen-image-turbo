#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Qwen-Image-2.1-Turbo 批量出图（diffusers + torch_npu，不依赖 ComfyUI）

提示词数据在 prompts/skeleton_data.py（骨架 × 槽位），本脚本负责展开计划 + 循环出图。

看计划（不跑模型）：
    python scripts/gen_images.py --dry-run                      # 每类 2000 张（默认）
    python scripts/gen_images.py --dry-run --small              # 每类 20 张小批量预览
    python scripts/gen_images.py --dry-run --count 1000         # 每类 1000 张
    python scripts/gen_images.py --dry-run --task A             # 只看任务 A

正式跑（一卡一个进程，由 run_batch.sh 分配卡）：
    ASCEND_RT_VISIBLE_DEVICES=4 python scripts/gen_images.py --num-shards 2 --shard 0

设计约束：
- 只下 diffusers 目录格式的权重（Qwen/Qwen-Image-2.1-Turbo），不是 ComfyUI 单文件；
- bf16，不走 int8/fp16；
- 8 步调度烘焙在权重里，默认不传步数；
- CFG=1（Turbo 原路径），负向提示词无效，排除项只能写进正向描述；
- 分辨率 1920×1088（16 的倍数 / 32 的倍数，1080p 无人机视频帧形态）。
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
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 让 skeleton_data 可导入
from env_local import default_model, default_out, load_env_local  # noqa: E402
from prompts import skeleton_data as SK  # noqa: E402

load_env_local()


# ---------------------------------------------------------------- 计划展开

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def evenly_pick(seq, n):
    """从组合列表里均匀取 n 个（按索引等间距），保证每个骨架/属性/机位/光照都被覆盖。"""
    if n >= len(seq):
        return list(seq)
    idxs = [int(round(i * (len(seq) - 1) / (n - 1))) for i in range(n)]
    return [seq[i] for i in idxs]


def build_plan(task=None, per_class=2000):
    """每个任务：骨架 × 属性 × 机位 × 光照 笛卡尔展开，再按三组目标张数均匀抽样。

    关键约束：机位视图对三组共用且不含任何目标词；目标尺度只在 pos 组追加，
    否则负样本会被强行画出目标（上一版正负样本混淆的根因）。
    """
    targets = SK.group_counts(per_class)
    plan = []
    for tname in SK.TASKS:
        if task and tname != task:
            continue
        for group in SK.GROUP_ORDER:
            target = targets[group]
            skeletons = SK.SKELETONS[tname][group]
            attrs = SK.ATTRIBUTES[tname].get(group, []) or [None]
            scales = SK.SCALES[tname] if group == "pos" else [None] * len(SK.CAMERA_VIEWS)
            combos = []
            for si, skel in enumerate(skeletons):
                for ai, attr in enumerate(attrs):
                    body = skel.replace("{tgt}", attr) if attr else skel
                    for ci, cam in enumerate(SK.CAMERA_VIEWS, 1):
                        scale = scales[ci - 1]
                        for li, light in enumerate(SK.LIGHTS, 1):
                            parts = [cam, body] + ([scale] if scale else []) + [light, SK.STYLE]
                            combos.append({
                                "task": tname, "group": group,
                                "skeleton": si, "attr": ai if attr else -1,
                                "camera": ci, "light": li,
                                "scale": scale or "",
                                "light_text": light,
                                "prompt": "，".join(parts),
                            })
            if target > len(combos):
                sys.exit(f"{tname}/{group} 组合数 {len(combos)} 小于目标 {target}，请增加骨架或属性")
            picked = evenly_pick(combos, target)
            seq = 0
            for c in picked:
                seq += 1
                c["id"] = f"{tname}_{group}_{seq:04d}"
                c["label"] = SK.GROUP_LABEL[group]
                c["is_violation"] = group == "pos"
                c["pool"] = "night" if c["light"] > len(SK.LIGHTS_DAY) else "day"
                c["seed"] = _seed_of(tname, group, c["skeleton"], c["attr"], c["camera"], c["light"])
                plan.append(c)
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
    pipe.set_progress_bar_config(disable=True)

    # 昇腾 NPU 兼容：QwenImage21Rope 把频率存成 complex64 并在 forward 里索引，
    # 昇腾 aclnnIndex 不支持 complex64（DT_COMPLEX64），这里把 RoPE 计算搬到 CPU（张量很小）。
    from npu_patches import apply_npu_patches
    apply_npu_patches(pipe)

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
    ap.add_argument("--out", default=default_out())
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--dtype", choices=["bf16", "fp16"], default="bf16")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1088)
    ap.add_argument("--task", choices=["A", "B", "C"])
    ap.add_argument("--count", type=int, default=2000, help="每类总量：1000 或 2000")
    ap.add_argument("--small", action="store_true", help="小批量预览：每类 正10/难负5/负5")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--steps", type=int, default=None, help="默认用权重内置的 8 步调度，别乱改")
    ap.add_argument("--cfg", type=float, default=None, help="默认 1；调高才可能让负向提示词生效")
    ap.add_argument("--vae-tiling", action="store_true", help="解码吃紧时开")
    ap.add_argument("--offload", action="store_true", help="显存吃紧时开，速度明显变慢")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--audit", nargs="+", metavar="META_JSONL")
    args = ap.parse_args()

    if args.audit:
        audit([Path(p) for p in args.audit])
        return

    for name, value in (("width", args.width), ("height", args.height)):
        if value % 32 != 0:
            sys.exit(f"{name}={value} 不是 32 的倍数；Qwen 的 VAE 是 16 倍压缩，宽高须为 32 的倍数")

    per_class = "small" if args.small else args.count
    plan = build_plan(args.task, per_class)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [item for i, item in enumerate(plan) if i % args.num_shards == args.shard]

    out_root = Path(args.out).expanduser()
    out_root.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        suffix = "_" + args.task if args.task else ""
        plan_csv = out_root / f"plan{suffix}.csv"
        with open(plan_csv, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "task", "group", "label", "is_violation",
                                                   "pool", "skeleton", "attr", "camera", "light",
                                                   "scale", "seed", "prompt"])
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
            "pool": item["pool"], "skeleton": item["skeleton"], "attr": item["attr"],
            "camera": item["camera"], "light": item["light"], "scale": item["scale"],
            "light_text": item["light_text"],
            "seed": item["seed"], "prompt": item["prompt"],
            "width": args.width, "height": args.height,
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
        print(f"{key}: {counts[key]}")
    print(f"总记录 {len(records)} 张，缺文件 {len(missing)}，损坏 {len(broken)}")
    if missing:
        print("缺失示例：" + ", ".join(missing[:5]))
    if broken:
        print("损坏示例：" + ", ".join(broken[:5]))
    if sizes:
        print("尺寸分布：" + ", ".join(f"{w}x{h}:{n}" for (w, h), n in sorted(sizes.items())))


if __name__ == "__main__":
    main()
