#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""消防车通道占用检测（400 张纯正样本）无人机文生图（Qwen-Image-2.1-Turbo / 原版，diffusers + torch_npu）

提示词数据在 prompts/prompt_data_fire_lane.py，设计依据《消防车通道占用提示词设计.md》：
合计 400 张纯正样本（机动车违停占道 85% + 非机动车扎堆/杂物堆放 15%），覆盖四大城市巡检场景群
（S1 广场菱形大网格 / S2 老城区支路口+地面黄字 / S3 伸缩门方框叉号网格 / S4 小区内消防道+地面黄字）。
默认输出 $DATA_ROOT/outputs/data_fire_lane/（base 变体为 data_fire_lane_base/），**不写任何元数据**，
断点续跑只看目标 PNG 是否已存在。

分辨率按需求直接以 1920×1088 渲染（尺寸需对齐 32），再裁去上下各 4 行得到 1920×1080 + 轻锐化，
不做 2K 渲染 + 下采样；全程 bf16（含 VAE）。两个变体共用这一条 1920×1088 → 1080 工作流。

两个变体（--variant）：
  turbo（默认）权重 model_index.json 烘焙了 8 步 sample_sigmas，**不传 steps / cfg**，保持 CFG=1。
  base（原版 Qwen-Image-2.1）权重没有 sample_sigmas，必须显式传 num_inference_steps（默认 40、不开 CFG）。

**VAE tiling 默认全程关闭**：Qwen VAE 默认 tile 256 / stride 192 会在平整路面上留下等间距接缝。
因此 OOM 时不再降级 tiling：清缓存原样重试一次，仍 OOM 则记 .fail 并在连续达 --max-oom 次时以退出码 42 换卡。

用法：
    python scripts/gen_fire_lane.py --dry-run          # 看计划、多维配比统计与 4 类场景示例（不加载模型）
    python scripts/gen_fire_lane.py --small            # 试跑：10 张（覆盖全部场景/占用物/光影）→ data_fire_lane_n10/
    python scripts/gen_fire_lane.py                    # 全量：400 张 → data_fire_lane/
    python scripts/gen_fire_lane.py --seed-salt 2      # 质检淘汰后换种子补图
    python scripts/gen_fire_lane.py --variant base --small

多卡（推荐用 supervisor，动态挑卡、卡不够自动换卡、已出 PNG 自动跳过）：
    bash scripts/run_fire_lane.sh --small
    bash scripts/run_fire_lane.sh
"""

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from env_local import base_model, data_root, default_model, load_env_local  # noqa: E402
from prompts import prompt_data_fire_lane as PD  # noqa: E402

load_env_local()

RENDER_SIZE = (1920, 1088)  # Qwen 尺寸需对齐 32；裁上下各 4 行
FINAL_SIZE = (1920, 1080)


# ---------------------------------------------------------------- 计划展开

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def counts_for(small, count):
    """每类张数：--small 固定 10；--count 统一覆盖；默认 400。"""
    if small:
        return {task: PD.SMALL_COUNT for task in PD.TASKS}
    if count:
        return {task: count for task in PD.TASKS}
    return dict(PD.COUNTS)


def build_plan(task=None, counts=None, salt=0):
    """取前 N 条独立提示词；文件编号与种子稳定，支持续跑和补图。"""
    counts = counts or dict(PD.COUNTS)
    plan = []
    for tname in PD.TASKS:
        if task and tname != task:
            continue
        try:
            items = PD.build_items(tname, counts[tname])
        except ValueError as exc:
            sys.exit(str(exc))
        for seq, entry in enumerate(items, 1):
            entry["seed"] = _seed_of(entry["prompt"], salt)
            entry["id"] = f"{tname}_{seq:04d}"
            plan.append(entry)
    return plan


def _fmt_dist(items, key, order, labels):
    total = len(items)
    parts = []
    for k in order:
        n = sum(1 for x in items if x[key] == k)
        if n:
            parts.append(f"{labels[k]} {n}({n / total:.1%})")
    return "，".join(parts)


def report(plan):
    """打印张数、唯一提示词数以及场景 / 标线 / 占用物 / 视角 / 光影配比统计。"""
    for tname in PD.TASKS:
        items = [p for p in plan if p["task"] == tname]
        if not items:
            continue
        total = len(items)
        motor_n = sum(1 for x in items if x["is_motor"])
        non_motor_n = total - motor_n
        print(f"\n== {tname}｜{PD.TASK_NAMES[tname]}：{total} 张，"
              f"唯一提示词 {len({p['prompt'] for p in items})} 条")
        print("   场景群：" + _fmt_dist(items, "scene_group", PD.SCENE_GROUPS, PD.SCENE_LABELS))
        print("   标线类：" + _fmt_dist(items, "marking_type", ("grid_only", "grid_with_text"), PD.MARKING_LABELS))
        print(f"   占用总比：机动车 {motor_n}({motor_n / total:.1%})，非机动车+杂物 {non_motor_n}({non_motor_n / total:.1%})")
        print("   占用细分：" + _fmt_dist(items, "occ_group", PD.OCC_GROUPS, PD.OCC_LABELS))
        print("   视角分布：" + _fmt_dist(items, "view_type", ("near_vertical", "steep_oblique"), PD.VIEW_LABELS))
        print("   光影分布：" + _fmt_dist(items, "light_type", ("overcast", "sunny", "evening_damp"), PD.LIGHT_LABELS))


# ---------------------------------------------------------------- 模型

def enable_vae_tiling(pipe, tile_size=512, stride=256):
    """开启 VAE tiling 并把重叠拉大（仅 --vae-tiling 显式开启时使用）。"""
    vae = getattr(pipe, "vae", None)
    if vae is None:
        return False
    try:
        vae.enable_tiling(tile_sample_min_size=tile_size, tile_sample_stride_size=stride)
        print(f"VAE tiling：tile={tile_size} stride={stride}（重叠 {tile_size - stride}px）", flush=True)
        return True
    except TypeError:
        pass
    except Exception as exc:
        print(f"VAE tiling 开启失败：{exc}")
        return False
    try:
        vae.enable_tiling()
    except Exception as exc:
        print(f"VAE tiling 开启失败：{exc}")
        return False
    for key, val in (("tile_sample_min_size", tile_size),
                     ("tile_sample_stride_size", stride),
                     ("tile_latent_min_size", tile_size // 8),
                     ("tile_latent_stride_size", stride // 8)):
        if hasattr(vae, key):
            setattr(vae, key, val)
    print(f"VAE tiling：tile={tile_size} stride={stride}（重叠 {tile_size - stride}px）", flush=True)
    return True


def load_pipeline(model, device, vae_tiling, tile_size, tile_stride):
    import torch
    try:
        import torch_npu  # noqa: F401
    except ImportError:
        if device.startswith("npu"):
            sys.exit("当前 python 没有 torch_npu，无法用 NPU")

    try:
        from diffusers import QwenImage21Pipeline
    except ImportError as exc:
        sys.exit(f"diffusers 里没有 QwenImage21Pipeline（{exc}），需要源码版 diffusers")

    try:  # 新版 diffusers 用 dtype，旧版用 torch_dtype
        pipe = QwenImage21Pipeline.from_pretrained(model, dtype=torch.bfloat16)
    except TypeError:
        pipe = QwenImage21Pipeline.from_pretrained(model, torch_dtype=torch.bfloat16)
    pipe = pipe.to(device)
    pipe.set_progress_bar_config(disable=True)

    # 昇腾 NPU 兼容：RoPE 的 complex64 索引搬到 CPU（DT_COMPLEX64 不支持）
    from npu_patches import apply_npu_patches
    apply_npu_patches(pipe)

    try:  # VAE 解码一律 bf16（fp16 会溢出出条带）
        pipe.vae.to(torch.bfloat16)
    except Exception:
        pass
    if vae_tiling:
        enable_vae_tiling(pipe, tile_size, tile_stride)
    return pipe, torch


def is_oom(exc):
    """宽松匹配：昇腾 OOM 常见 'Out of memory' / 'HBM has not enough space' / 'failed to alloc'。"""
    text = f"{type(exc).__name__} {exc}".lower()
    return ("outofmemory" in text.replace(" ", "")
            or "out of memory" in text
            or ("hbm" in text and "not enough" in text)
            or "failed to alloc" in text)


def call_kwargs(pipe, use_kv_cache=True):
    """pipeline 支持就打开 KV cache（省文本编码时间）；--no-kv-cache 时不传。"""
    if not use_kv_cache:
        return {}
    import inspect
    if "use_kv_cache" in inspect.signature(pipe.__call__).parameters:
        return {"use_kv_cache": True}
    return {}


def generate(pipe, torch, item, extra, steps=0, true_cfg=1.0, negative_prompt=""):
    """turbo 不传 steps / cfg（保持权重烘焙的 8 步调度与 CFG=1）；
    base 必须显式传 num_inference_steps；仅 true_cfg>1 才传 true_cfg_scale 与 negative_prompt。"""
    kwargs = dict(extra)
    if steps > 0:
        kwargs["num_inference_steps"] = steps
    if true_cfg > 1.0:
        kwargs["true_cfg_scale"] = true_cfg
        kwargs["negative_prompt"] = negative_prompt
    gen = torch.Generator(device="cpu").manual_seed(item["seed"])
    return pipe(prompt=item["prompt"], width=RENDER_SIZE[0], height=RENDER_SIZE[1],
                generator=gen, **kwargs).images[0]


def probe_free_hbm_gb():
    """加载权重之前的空闲显存（GB）；无 NPU 或读不到返回 None。仅用于日志留痕。"""
    try:
        import torch
        import torch_npu  # noqa: F401
    except ImportError:
        return None
    try:
        free_b, _ = torch.npu.mem_get_info()
        return free_b / 1024**3
    except Exception:
        return None


def mem_note():
    """每张图后的显存附注：本进程峰值分配与设备空闲（GB）。"""
    try:
        import torch
        import torch_npu  # noqa: F401
        peak = torch.npu.max_memory_allocated() / 1024**3
        free_b, _ = torch.npu.mem_get_info()
        return f" 峰值分配{peak:.1f}GB 设备空闲{free_b / 1024**3:.1f}GB"
    except Exception:
        return ""


# ---------------------------------------------------------------- 导出（1920×1088 裁剪为 1920×1080）

def export_native_image(image):
    """原生 1920×1088 结果仅裁去上下各 4 行，不缩放；裁后做轻量锐化。"""
    from PIL import ImageFilter

    if image.size != RENDER_SIZE:
        raise ValueError(f"模型返回尺寸 {image.size}，预期 {RENDER_SIZE}")
    image = image.convert("RGB")
    top = (RENDER_SIZE[1] - FINAL_SIZE[1]) // 2
    image = image.crop((0, top, FINAL_SIZE[0], top + FINAL_SIZE[1]))
    return image.filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=3))


# ---------------------------------------------------------------- 主流程

def guard_out_dir(path, variant):
    """本任务必须与所有既有数据集隔离；base 与 turbo 之间也强制隔离。"""
    blocked = ("dataset_", "data_v3", "data_second_batch", "data_banner_guardrail", "data_ai_studio")
    if any(part.startswith(blocked) for part in path.parts):
        sys.exit(f"拒绝写入 {path}：本任务只写 data_fire_lane* 目录。")
    if path.is_dir() and any(path.glob("metadata_shard*.jsonl")):
        sys.exit(f"拒绝写入 {path}：检测到其他版本的元数据文件，请使用独立输出目录。")
    name = path.name
    if variant == "base" and (name == "data_fire_lane" or name.startswith("data_fire_lane_n")):
        sys.exit(f"拒绝写入 {path}：base 产物必须与 turbo 隔离（默认 data_fire_lane_base*）。")
    if variant == "turbo" and name.startswith("data_fire_lane_base"):
        sys.exit(f"拒绝写入 {path}：turbo 产物不能写进 base 目录。")


def main():
    ap = argparse.ArgumentParser(
        description="消防车通道占用检测（400 张纯正样本）文生图（Qwen-Image-2.1-Turbo / 原版）")
    ap.add_argument("--variant", choices=("turbo", "base"), default="turbo",
                    help="turbo：沿用权重烘焙的 8 步调度；base：原版，默认 40 步、不开 CFG")
    ap.add_argument("--model", default=None,
                    help="默认按 --variant 取 $MODEL（turbo）或 $MODEL_BASE（base）")
    ap.add_argument("--out", default=None,
                    help="默认 $DATA_ROOT/outputs/data_fire_lane（base 为 data_fire_lane_base）；"
                         "--small / --count 时追加 _nN")
    ap.add_argument("--steps", type=int, default=None,
                    help="base 默认 40（权重无 sample_sigmas，必须显式给）；turbo 默认 0（不传）")
    ap.add_argument("--true-cfg-scale", type=float, default=1.0,
                    help=">1 才开 CFG，且必须同时给 --negative-prompt；每步计算量与显存都翻倍")
    ap.add_argument("--negative-prompt", default="", help="仅 --true-cfg-scale>1 时生效")
    ap.add_argument("--no-kv-cache", action="store_true",
                    help="不传 use_kv_cache（base 开 CFG 后若报 KV cache 相关错误可关）")
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--task", choices=PD.TASKS)
    ap.add_argument("--small", action="store_true",
                    help=f"小批量试跑：{PD.SMALL_COUNT} 张（覆盖 S1~S4、占用物与光影），输出到独立目录")
    ap.add_argument("--count", type=int, default=0, help="覆盖张数（默认 400）")
    ap.add_argument("--limit", type=int, default=0, help="只跑计划里的前 N 张（调试用）")
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--seed-salt", type=int, default=0, help="质检淘汰补图时换种子")
    ap.add_argument("--vae-tiling", action="store_true",
                    help="默认关闭；开启后平整路面会出现等间距接缝，仅在显存确实不够时手动用")
    ap.add_argument("--tile-size", type=int, default=512)
    ap.add_argument("--tile-stride", type=int, default=256, help="重叠 = tile-size - tile-stride")
    ap.add_argument("--dynamic", action="store_true",
                    help="队列认领模式：多进程共享同一计划，.png 跳过、.lck 认领、.fail 标记失败")
    ap.add_argument("--max-oom", type=int, default=3,
                    help="--dynamic 下连续 OOM 超过此次数以退出码 42 退出（让 supervisor 换卡）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.small and args.count:
        sys.exit("--small 与 --count 只能用一个")
    if args.count < 0:
        sys.exit("--count 不能为负")

    is_base = args.variant == "base"
    model = args.model or (base_model() if is_base else default_model())
    steps = args.steps if args.steps is not None else (40 if is_base else 0)
    if steps < 0:
        sys.exit("--steps 不能为负")
    if args.true_cfg_scale > 1.0 and not args.negative_prompt.strip():
        sys.exit("--true-cfg-scale>1 必须同时给 --negative-prompt，否则 CFG 没有负向分支")
    log_tag = "fire_lane_base" if is_base else "fire_lane"

    counts = counts_for(args.small, args.count)
    plan = build_plan(args.task, counts, args.seed_salt)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [p for i, p in enumerate(plan) if i % args.num_shards == args.shard]

    if args.out:
        out_root = Path(args.out).expanduser()
    else:
        dir_name = "data_fire_lane_base" if is_base else "data_fire_lane"
        out_root = Path(data_root()) / "outputs" / dir_name
        uniform = args.small or (args.count and args.count != PD.COUNTS[PD.TASKS[0]])
        if uniform:
            out_root = out_root.with_name(f"{dir_name}_n{counts[PD.TASKS[0]]}")
    guard_out_dir(out_root, args.variant)

    if args.dry_run:
        report(plan)
        for sg in PD.SCENE_GROUPS:
            sample = next((p for p in plan if p["scene_group"] == sg), None)
            if sample:
                print(
                    f"\n示例（{sample['id']}｜{PD.SCENE_LABELS[sg]}｜"
                    f"{PD.OCC_LABELS[sample['occ_group']]}｜"
                    f"{PD.LIGHT_LABELS[sample['light_type']]}）："
                )
                print(sample["prompt"])
        print(f"\n计划合计 {len(plan)} 张")
        print(f"EXPECTED={len(plan)}")
        for t in PD.TASKS:
            print(f"EXPECTED_{t}={sum(1 for item in plan if item['task'] == t)}")
        print(f"OUT_DIR={out_root}")
        print(f"VARIANT={args.variant}")
        print(f"LOG_TAG={log_tag}")
        print(f"MODEL={model}")
        print(f"STEPS={steps}")
        print(f"TRUE_CFG={args.true_cfg_scale}")
        return

    if not Path(model).expanduser().is_dir():
        sys.exit(f"模型目录不存在：{model}（需要 diffusers 目录格式）")
    out_root.mkdir(parents=True, exist_ok=True)

    pre_tiling = bool(args.vae_tiling)
    free_gb = probe_free_hbm_gb()
    if free_gb is not None:
        print(f"加载前空闲显存 {free_gb:.0f}GB", flush=True)
    if pre_tiling:
        print("已按 --vae-tiling 开启 VAE tiling（注意：平整路面可能出现等间距接缝）", flush=True)
    sampling = f"steps={steps or '权重烘焙调度'} true_cfg={args.true_cfg_scale}"
    print(f"变体 {args.variant}｜模型 {model}｜{sampling}", flush=True)

    pipe, torch = load_pipeline(model, args.device, pre_tiling, args.tile_size,
                                args.tile_stride)
    extra = call_kwargs(pipe, use_kv_cache=not args.no_kv_cache)

    ok = fail = skip = 0
    oom_streak = 0
    started = time.time()
    for idx, item in enumerate(plan, 1):
        dest_dir = out_root / item["task"]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f'{item["id"]}.png'
        if dest.exists():  # 断点续跑：无元数据，只看 PNG 是否已存在
            skip += 1
            continue

        lock = None
        if args.dynamic:
            if dest.with_suffix(".fail").exists():
                skip += 1  # 本轮已失败过，跳过；supervisor 下一轮会清标记重试
                continue
            lock = dest.with_suffix(".lck")
            try:  # 原子认领：别的 worker 已持锁就跳过
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
            except OSError:
                skip += 1
                continue

        t0 = time.time()
        tmp = dest.with_name(dest.name + ".tmp")
        try:
            try:
                image = generate(pipe, torch, item, extra, steps, args.true_cfg_scale,
                                 args.negative_prompt)
            except Exception as exc:
                # OOM 时只清缓存原样重试一次，绝不降级 tiling（接缝不可接受）；
                # 仍 OOM 就抛出去记 .fail，交给 supervisor 换一张显存充裕的卡。
                if not is_oom(exc):
                    raise
                try:
                    torch.npu.empty_cache()
                except Exception:
                    pass
                print(f'  [{item["id"]}] 显存不足，清缓存后原样重试（不开 tiling，避免接缝）', flush=True)
                image = generate(pipe, torch, item, extra, steps, args.true_cfg_scale,
                                 args.negative_prompt)
            export_native_image(image).save(tmp, format="PNG")
            os.replace(tmp, dest)  # 原子落盘，杜绝半写 PNG
            oom_streak = 0
        except Exception as exc:
            fail += 1
            try:
                tmp.unlink()
            except OSError:
                pass
            if lock is not None:
                dest.with_suffix(".fail").write_text(f"{type(exc).__name__}: {exc}", encoding="utf-8")
            print(f'  [{item["id"]}] 失败：{type(exc).__name__}: {exc}', flush=True)
            if is_oom(exc):
                oom_streak += 1
                if args.dynamic and oom_streak >= args.max_oom:
                    print(f"连续 {oom_streak} 次 OOM，退出码 42，让 supervisor 换一张显存充裕的卡", flush=True)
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
        eta = avg * (len(plan) - idx)
        print(f'[{idx}/{len(plan)}] {item["id"]} {time.time() - t0:.1f}s '
              f'平均{avg:.1f}s 预计剩余{eta / 60:.0f}min{mem_note()}', flush=True)

    print(f"结束：成功 {ok} 张，跳过已存在 {skip} 张，失败 {fail} 张 → {out_root}")


if __name__ == "__main__":
    main()
