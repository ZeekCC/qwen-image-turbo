#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""两轮车违法载人（700 张）与三轮车违法载人（700 张）无人机中空陡斜俯拍文生图 v4（基于 v2 精确基线：三轮两段式骨架修复 + 两轮靠路边且含驾共 3 人，Qwen-Image-2.1 base / Turbo）

提示词数据在 prompts/prompt_data_illegal_passenger.py（v4），设计依据《两轮车和三轮车违法载人提示词设计.md》：
严格保留 v2（4425908）的 `32~40m / 58°~68°` 越顶陡俯高度与 1:1 真实比例尺，合计 1400 张纯正样本：
  - two_wheeler_overload  两轮车违法载人检测（700 张：100% 靠路边/非机动车道行驶 + 含驾驶人严格总共 3 人，8 大高发道路场景 × 6 类形态 × 4 档 32~40m/58°~68° 陡俯视角 × 5 类真实自然光影）
  - tricycle_overload     三轮车违法载人检测（700 张：严格 ≥2 人同乘，前后两段式三轮骨架与一体式前半棚消除澡盆/悬浮顶畸变，8 大高发道路与院坪场景 × 6 类形态 × 4 档 32~40m/58°~68° 陡俯视角 × 5 类真实自然光影）

默认输出 $DATA_ROOT/outputs/data_illegal_passenger_v4/（turbo 为 data_illegal_passenger_v4_turbo/，
--small / --count 时自动追加 _nN），与旧版 v1~v3 及所有既有数据集严格物理隔离，
**不写任何元数据**，断点续跑只看目标 PNG 是否已存在。

模型与采样策略（默认原版 Qwen-Image-2.1 base，支持 --variant turbo 加速试跑）：
  - base 默认权重取 $MODEL_BASE（缺省 $DATA_ROOT/models/Qwen-Image-2.1），显式传 num_inference_steps（默认 40 步、不开 CFG）；
  - turbo 可选权重取 $MODEL（缺省 $DATA_ROOT/models/Qwen-Image-2.1-Turbo），沿用权重烘焙 8 步调度、CFG=1；
  - 如需开 CFG 必须同时给 --true-cfg-scale>1 与 --negative-prompt（显存与耗时翻倍；报 KV cache 错可加 --no-kv-cache）；
  - 分辨率原生以 1920×1088 渲染（对齐 32），仅裁去上下各 4 行导出 1920×1080 RGB PNG（不做 UnsharpMask 锐化，避免过锐数码白边）；全程 bf16（含 VAE）。

**VAE tiling 默认全程关闭**：避免默认分块在道路柏油路面、水泥村道与街景建筑上留下等间距网格接缝。
OOM 时不再降级 tiling：清缓存原样重试一次，仍 OOM 则记 .fail 并在连续达 --max-oom 次时以退出码 42 换卡。

用法：
    python scripts/gen_illegal_passenger.py --dry-run                             # 看全量 1400 张计划、多维配比与示例（不加载模型）
    python scripts/gen_illegal_passenger.py --small --dry-run                     # 看每类 15 张（共 30 张）试跑计划
    python scripts/gen_illegal_passenger.py --small                               # 试跑：每类 15 张（base 40步）→ data_illegal_passenger_v4_n15/
    python scripts/gen_illegal_passenger.py --task two_wheeler_overload --small   # 只试跑两轮车违法载人 15 张
    python scripts/gen_illegal_passenger.py --task tricycle_overload --small      # 只试跑三轮车违法载人 15 张
    python scripts/gen_illegal_passenger.py                                       # 全量：两类各 700 张，共 1400 张 → data_illegal_passenger_v4/
    python scripts/gen_illegal_passenger.py --variant turbo --small               # Turbo 试跑 → data_illegal_passenger_v4_turbo_n15/
    python scripts/gen_illegal_passenger.py --seed-salt 2                         # 质检淘汰后换种子补图

多卡（推荐用 supervisor，动态挑卡、卡不够自动换卡、已出 PNG 自动跳过）：
    bash scripts/run_illegal_passenger_small.sh
    bash scripts/run_illegal_passenger.sh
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
from prompts import prompt_data_illegal_passenger as PD  # noqa: E402

load_env_local()

RENDER_SIZE = (1920, 1088)  # Qwen 尺寸需对齐 32；裁上下各 4 行
FINAL_SIZE = (1920, 1080)


# ---------------------------------------------------------------- 计划展开

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def counts_for(small, count):
    """每类张数：--small 固定 PD.SMALL_COUNT（15）；--count 统一覆盖；默认各 700（合计 1400）。"""
    if small:
        return {task: PD.SMALL_COUNT for task in PD.TASKS}
    if count:
        return {task: count for task in PD.TASKS}
    return dict(PD.COUNTS)


def build_plan(task=None, counts=None, salt=0):
    """每类取前 N 条独立提示词；文件编号与种子稳定，支持续跑和补图。"""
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
    """打印张数、唯一提示词数以及 道路场景 / 违法载人形态 / 俯拍视角 / 自然光影 四维配比统计。"""
    for tname in PD.TASKS:
        items = [p for p in plan if p["task"] == tname]
        if not items:
            continue
        total = len(items)
        print(f"\n== {tname}｜{PD.TASK_NAMES[tname]}：{total} 张，"
              f"唯一提示词 {len({p['prompt'] for p in items})} 条")
        print("   场景分布：" + _fmt_dist(
            items, "scene_group", PD.SCENE_GROUPS_BY_TASK[tname], PD.SCENE_LABELS_BY_TASK[tname]))
        print(f"   {PD.PATTERN_AXIS_TITLE[tname]}：" + _fmt_dist(
            items, "pattern_type", PD.PATTERN_GROUPS_BY_TASK[tname], PD.PATTERN_LABELS_BY_TASK[tname]))
        print("   俯拍视角：" + _fmt_dist(
            items, "view_type", PD.VIEW_GROUPS_BY_TASK[tname], PD.VIEW_LABELS_BY_TASK[tname]))
        print("   光影天气：" + _fmt_dist(
            items, "light_type", PD.LIGHT_GROUPS_BY_TASK[tname], PD.LIGHT_LABELS_BY_TASK[tname]))


def _print_samples(plan):
    """每类打印 4 条跨场景与跨形态的代表性示例，便于 --dry-run 人工抽检。"""
    for tname in PD.TASKS:
        items = [p for p in plan if p["task"] == tname]
        if not items:
            continue
        picked = []
        used_scene, used_pat = set(), set()
        for it in items:
            if it["scene_group"] not in used_scene and it["pattern_type"] not in used_pat:
                picked.append(it)
                used_scene.add(it["scene_group"])
                used_pat.add(it["pattern_type"])
                if len(picked) >= 4:
                    break
        for sample in picked:
            print(
                f"\n示例（{sample['id']}｜{PD.SCENE_LABELS_BY_TASK[tname][sample['scene_group']]}｜"
                f"{PD.PATTERN_LABELS_BY_TASK[tname][sample['pattern_type']]}｜"
                f"{PD.VIEW_LABELS_BY_TASK[tname][sample['view_type']]}｜"
                f"{PD.LIGHT_LABELS_BY_TASK[tname][sample['light_type']]}）："
            )
            print(sample["prompt"])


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
    """turbo 不传 steps / cfg（保持权重烘焙的 8 步 sample_sigmas 与 CFG=1）；
    base 必须显式传 num_inference_steps（默认 40）；仅 true_cfg>1 才传 true_cfg_scale 与 negative_prompt。"""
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
    """原生 1920×1088 结果仅裁去上下各 4 行，不缩放、不加 UnsharpMask（避免原生 1080p 过锐数码白边）。"""
    if image.size != RENDER_SIZE:
        raise ValueError(f"模型返回尺寸 {image.size}，预期 {RENDER_SIZE}")
    image = image.convert("RGB")
    top = (RENDER_SIZE[1] - FINAL_SIZE[1]) // 2
    return image.crop((0, top, FINAL_SIZE[0], top + FINAL_SIZE[1]))


# ---------------------------------------------------------------- 主流程

def guard_out_dir(path, variant):
    """本任务 v4 与旧版 v1~v3 及所有既有数据集严格物理隔离，base 与 turbo 之间也强制隔离。"""
    blocked = (
        "dataset_", "data_v3", "data_second_batch",
        "data_banner_guardrail", "data_ai_studio",
        "data_fire_lane", "data_trash_overflow",
        "data_road_construction", "data_facade_damage",
        "data_slope_hazard", "data_road_marking_blur",
        "data_traffic_congestion", "data_billboard",
        "data_fall_sidewalk", "data_forest_vegetation",
    )
    if any(part.startswith(blocked) for part in path.parts):
        sys.exit(f"拒绝写入 {path}：本任务 v4 只写 data_illegal_passenger_v4* 目录，避免与其他任务混写。")
    if path.is_dir() and any(path.glob("metadata_shard*.jsonl")):
        sys.exit(f"拒绝写入 {path}：检测到其他版本的元数据文件，请使用独立输出目录。")
    name = path.name
    if name in (
        "data_illegal_passenger", "data_illegal_passenger_v1",
        "data_illegal_passenger_v2", "data_illegal_passenger_v3",
    ) or name.startswith((
        "data_illegal_passenger_n", "data_illegal_passenger_turbo",
        "data_illegal_passenger_v1_", "data_illegal_passenger_v2_", "data_illegal_passenger_v3_",
    )):
        sys.exit(f"拒绝写入 {path}：v4 产物必须与旧版 v1~v3 隔离（默认 data_illegal_passenger_v4*）。")
    if variant == "base" and "turbo" in name:
        sys.exit(f"拒绝写入 {path}：base 产物不能写进 turbo 目录。")
    if variant == "turbo" and (
        name == "data_illegal_passenger_v4"
        or name.startswith("data_illegal_passenger_v4_n")
    ):
        sys.exit(f"拒绝写入 {path}：turbo 产物必须与 base 隔离（默认 data_illegal_passenger_v4_turbo*）。")


def main():
    ap = argparse.ArgumentParser(
        description="两轮车违法载人（700 张）与三轮车违法载人（700 张）无人机中空陡斜俯拍文生图 v4（Qwen-Image-2.1 base / Turbo）")
    ap.add_argument("--variant", choices=("base", "turbo"), default="base",
                    help="base（默认）：原版 40 步、不开 CFG；turbo：沿用权重烘焙的 8 步调度、CFG=1")
    ap.add_argument("--model", default=None,
                    help="默认按 --variant 取 $MODEL_BASE（base）或 $MODEL（turbo）")
    ap.add_argument("--out", default=None,
                    help="默认 $DATA_ROOT/outputs/data_illegal_passenger_v4（turbo 为 data_illegal_passenger_v4_turbo）；"
                         "--small / --count 时追加 _nN")
    ap.add_argument("--steps", type=int, default=None,
                    help="base 默认 40（必须 >0）；turbo 默认 0（不传，保持权重烘焙 8 步调度）")
    ap.add_argument("--true-cfg-scale", type=float, default=1.0,
                    help=">1 才开 CFG，且必须同时给 --negative-prompt；每步计算量与显存都翻倍")
    ap.add_argument("--negative-prompt", default="", help="仅 --true-cfg-scale>1 时生效")
    ap.add_argument("--no-kv-cache", action="store_true",
                    help="不传 use_kv_cache（开 CFG 后若报 KV cache 相关错误可关）")
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--task", choices=PD.TASKS,
                    help="只生成某一类：two_wheeler_overload 或 tricycle_overload")
    ap.add_argument("--small", action="store_true",
                    help=f"小批量试跑：每类 {PD.SMALL_COUNT} 张（共 {PD.SMALL_COUNT * len(PD.TASKS)} 张，全覆盖 8 场景 × 6 形态 × 4 视角 × 5 光照），输出到独立目录")
    ap.add_argument("--count", type=int, default=0, help="覆盖每类张数（默认各 700，共 1400）")
    ap.add_argument("--limit", type=int, default=0, help="只跑计划里的前 N 张（调试用）")
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--seed-salt", type=int, default=0, help="质检淘汰补图时换种子")
    ap.add_argument("--vae-tiling", action="store_true",
                    help="默认关闭；开启后大片柏油路面与水泥街道可能出现等间距接缝，仅在显存确实不够时手动用")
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

    is_turbo = args.variant == "turbo"
    model = args.model or (default_model() if is_turbo else base_model())
    steps = args.steps if args.steps is not None else (0 if is_turbo else 40)
    if steps < 0 or (not is_turbo and steps <= 0):
        sys.exit("原版 Qwen-Image-2.1 权重无 sample_sigmas，--steps 必须大于 0（推荐 40）")
    if args.true_cfg_scale > 1.0 and not args.negative_prompt.strip():
        sys.exit("--true-cfg-scale>1 必须同时给 --negative-prompt，否则 CFG 没有负向分支")
    log_tag = "illegal_passenger_v4_turbo" if is_turbo else "illegal_passenger_v4_base"

    counts = counts_for(args.small, args.count)
    plan = build_plan(args.task, counts, args.seed_salt)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [p for i, p in enumerate(plan) if i % args.num_shards == args.shard]

    if args.out:
        out_root = Path(args.out).expanduser()
    else:
        dir_name = "data_illegal_passenger_v4_turbo" if is_turbo else "data_illegal_passenger_v4"
        out_root = Path(data_root()) / "outputs" / dir_name
        uniform = args.small or (args.count and args.count != PD.COUNTS[PD.TASKS[0]])
        if uniform:
            out_root = out_root.with_name(f"{dir_name}_n{counts[PD.TASKS[0]]}")
    guard_out_dir(out_root, args.variant)

    if args.dry_run:
        report(plan)
        _print_samples(plan)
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
        sys.exit(f"模型目录不存在：{model}（需要 diffusers 目录格式权重）")
    out_root.mkdir(parents=True, exist_ok=True)

    pre_tiling = bool(args.vae_tiling)
    free_gb = probe_free_hbm_gb()
    if free_gb is not None:
        print(f"加载前空闲显存 {free_gb:.0f}GB", flush=True)
    if pre_tiling:
        print("已按 --vae-tiling 开启 VAE tiling（注意：路面与街景可能出现等间距接缝）", flush=True)
    sampling = f"steps={steps or '权重烘焙8步调度'} true_cfg={args.true_cfg_scale}"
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
