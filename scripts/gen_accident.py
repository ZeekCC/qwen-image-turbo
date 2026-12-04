#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Formal100 traffic-accident image-editing batch generator.

Each task is generated from each background with a fixed number of unique seeds.
The reference photographs stay outside Git under $DATA_ROOT/references/formal100.
"""

import argparse
import hashlib
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from env_local import data_root, default_model, load_env_local  # noqa: E402
from gen_v3 import (call_kwargs, enable_vae_tiling, is_oom, load_pipeline,
                    probe_free_hbm_gb)  # noqa: E402

load_env_local()

TASKS = ("rear_end", "sideswipe", "barrier", "chain")
PROMPT_FILE = Path(__file__).resolve().parent.parent / "交通事故检测_数据生成提示词_formal100_v3_strict.txt"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_INPUT = Path(data_root()) / "references" / "formal100"
DEFAULT_OUTPUT = Path(data_root()) / "outputs" / "traffic_accident_formal100_strict1920_v3"
RENDER_SIZE = (1920, 1088)  # Diffusers aligns dimensions down to multiples of 32.
FINAL_SIZE = (1920, 1080)


def load_prompts(path=PROMPT_FILE):
    text = Path(path).read_text(encoding="utf-8-sig")
    headings = list(re.finditer(r"(?m)^\s*\d+\s+[^\r\n]*(?:\(|（)([a-z_]+)(?:\)|）)\s*$", text))
    prompts = {}
    for i, match in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        body = text[match.end():end].strip()
        key = match.group(1)
        if key in prompts or not body:
            raise ValueError(f"提示词文件场景重复或正文为空：{key}")
        prompts[key] = body
    missing = set(TASKS) - prompts.keys()
    if missing:
        raise ValueError(f"提示词文件缺少场景：{', '.join(sorted(missing))}")
    return prompts


def background_order(path):
    match = re.search(r"(\d+)$", path.stem)
    return (int(match.group(1)) if match else 10**9, path.name.lower())


def select_backgrounds(input_dir, limit=0):
    files = sorted((p for p in input_dir.iterdir()
                    if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES), key=background_order)
    if not files:
        sys.exit(f"参考图目录没有支持的图片：{input_dir}")
    if limit <= 0 or limit >= len(files):
        return files
    if limit == 1:
        return [files[0]]
    # Spread a pilot over the full source set rather than using adjacent frames.
    indices = [round(i * (len(files) - 1) / (limit - 1)) for i in range(limit)]
    return [files[i] for i in indices]


def seed_for(background, task, slot, salt):
    payload = f"{background.name}|{task}|{slot}|{salt}".encode("utf-8")
    return int(hashlib.sha256(payload).hexdigest()[:12], 16)


def build_plan(input_dir, tasks=None, background_limit=0, seed_count=4, salt=0):
    prompts = load_prompts()
    backgrounds = select_backgrounds(input_dir, background_limit)
    selected_tasks = tasks or TASKS
    plan = []
    for task in selected_tasks:
        for background in backgrounds:
            for slot in range(1, seed_count + 1):
                plan.append({
                    "task": task,
                    "background": background,
                    "slot": slot,
                    "seed": seed_for(background, task, slot, salt),
                    "prompt": prompts[task],
                    "id": f"{background.stem}_seed{slot:02d}",
                })
    return plan


def report(plan, output):
    print(f"参考图数：{len({item['background'] for item in plan})}")
    for task in TASKS:
        items = [item for item in plan if item["task"] == task]
        if items:
            print(f"{task}: {len(items)} 张（{len({x['background'] for x in items})} 背景 × "
                  f"{len({x['slot'] for x in items})} seeds）")
            print(f"示例：{items[0]['background'].name} → {items[0]['id']}.png")
    print(f"计划合计 {len(plan)} 张")
    print(f"模型生成尺寸：{RENDER_SIZE[0]}×{RENDER_SIZE[1]}；裁边后 PNG：{FINAL_SIZE[0]}×{FINAL_SIZE[1]}")
    print(f"EXPECTED={len(plan)}")
    for task in TASKS:
        print(f"EXPECTED_{task}={sum(1 for item in plan if item['task'] == task)}")
    print(f"OUT_DIR={output}")


def generate(pipe, torch, item, extra):
    from PIL import Image

    with Image.open(item["background"]) as src:
        reference = src.convert("RGBA")
    generator = torch.Generator(device="cpu").manual_seed(item["seed"])
    # Qwen-Image-2.1-Turbo accepts the reference image and edit instruction together.
    # Leave output_resolution at the previous pilot's default for conditioning-image preprocessing.
    return pipe(prompt=item["prompt"], image=reference,
                width=RENDER_SIZE[0], height=RENDER_SIZE[1],
                generator=generator, **extra).images[0]


def export_native_image(image):
    from PIL import Image, ImageFilter

    if image.size != RENDER_SIZE:
        raise ValueError(f"模型返回尺寸 {image.size}，预期 {RENDER_SIZE}")
    image = image.convert("RGB")
    # Crop four rows from top and bottom; keep native pixel scale without resizing.
    image = image.crop((0, 4, FINAL_SIZE[0], 4 + FINAL_SIZE[1]))
    return image.filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=3))


def main():
    ap = argparse.ArgumentParser(description="Formal100 参考图交通事故图生图")
    ap.add_argument("--model", default=default_model())
    ap.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT,
                    help="默认 $DATA_ROOT/references/formal100")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--task", choices=TASKS, action="append",
                    help="可重复指定；省略时生成全部四类")
    ap.add_argument("--background-limit", type=int, default=0,
                    help="均匀分布抽取 N 张背景；0 表示使用全部")
    ap.add_argument("--seed-count", type=int, default=4,
                    help="每个背景/类别的种子数，默认 4")
    ap.add_argument("--seed-salt", type=int, default=0)
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--dynamic", action="store_true")
    ap.add_argument("--max-oom", type=int, default=3)
    ap.add_argument("--vae-tiling", action="store_true")
    ap.add_argument("--tile-size", type=int, default=1024)
    args = ap.parse_args()

    input_dir = args.input_dir.expanduser()
    if not input_dir.is_dir():
        sys.exit(f"参考图目录不存在：{input_dir}")
    out_root = args.out.expanduser() if args.out else DEFAULT_OUTPUT
    input_abs = input_dir.resolve()
    output_abs = out_root.resolve()
    if output_abs == input_abs or input_abs in output_abs.parents:
        sys.exit("输出目录不能位于参考图目录内")
    if args.seed_count < 1 or args.background_limit < 0:
        sys.exit("--seed-count 必须大于 0，--background-limit 不能小于 0")

    try:
        plan = build_plan(input_dir, args.task, args.background_limit,
                          args.seed_count, args.seed_salt)
    except (OSError, ValueError) as exc:
        sys.exit(f"计划展开失败：{exc}")
    if args.out is None and args.background_limit:
        if args.background_limit == 10 and args.task == ["rear_end"]:
            out_root = DEFAULT_OUTPUT.with_name("traffic_accident_pilot40_strict1920_v3")
        else:
            out_root = DEFAULT_OUTPUT.with_name(f"traffic_accident_n{args.background_limit}_strict1920_v3")

    if args.dry_run:
        report(plan, out_root)
        print(f"RENDER_SIZE={RENDER_SIZE[0]}x{RENDER_SIZE[1]}")
        print(f"FINAL_SIZE={FINAL_SIZE[0]}x{FINAL_SIZE[1]}")
        print("提示词示例：" + plan[0]["prompt"])
        return

    if not Path(args.model).expanduser().is_dir():
        sys.exit(f"模型目录不存在：{args.model}")
    out_root.mkdir(parents=True, exist_ok=True)

    free_gb = probe_free_hbm_gb() if not args.vae_tiling else None
    pre_tiling = args.vae_tiling or (free_gb is not None and free_gb < 46)
    pipe, torch = load_pipeline(args.model, args.device, pre_tiling, args.tile_size)
    extra = call_kwargs(pipe)
    tiling_on = pre_tiling
    ok = fail = skip = oom_streak = 0
    started = time.time()

    for index, item in enumerate(plan, 1):
        out_dir = out_root / item["task"]
        out_dir.mkdir(parents=True, exist_ok=True)
        dest = out_dir / f"{item['background'].stem}_seed{item['slot']:02d}.png"
        if dest.exists():
            skip += 1
            continue
        lock = None
        if args.dynamic:
            if dest.with_suffix(".fail").exists():
                skip += 1
                continue
            lock = dest.with_suffix(".lck")
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
            except OSError:
                skip += 1
                continue

        tmp = dest.with_name(dest.name + ".tmp")
        start = time.time()
        try:
            try:
                image = generate(pipe, torch, item, extra)
            except Exception as exc:
                if not is_oom(exc) or tiling_on:
                    raise
                try:
                    torch.npu.empty_cache()
                except Exception:
                    pass
                tiling_on = enable_vae_tiling(pipe, args.tile_size)
                image = generate(pipe, torch, item, extra)
            export_native_image(image).save(tmp, format="PNG")
            os.replace(tmp, dest)
            oom_streak = 0
        except Exception as exc:
            fail += 1
            try:
                tmp.unlink()
            except OSError:
                pass
            if lock is not None:
                dest.with_suffix(".fail").write_text(f"{type(exc).__name__}: {exc}", encoding="utf-8")
            print(f"[{item['task']}/{item['id']}] 失败：{type(exc).__name__}: {exc}", flush=True)
            if is_oom(exc):
                oom_streak += 1
                if args.dynamic and oom_streak >= args.max_oom:
                    sys.exit(42)
            continue
        finally:
            if lock is not None:
                try:
                    lock.unlink()
                except OSError:
                    pass
        ok += 1
        avg = (time.time() - started) / ok
        eta = avg * (len(plan) - index)
        print(f"[{index}/{len(plan)}] {item['task']}/{item['id']} "
              f"{time.time() - start:.1f}s ETA {eta / 60:.0f}min", flush=True)

    print(f"结束：成功 {ok}，跳过 {skip}，失败 {fail} → {out_root}", flush=True)


if __name__ == "__main__":
    main()
