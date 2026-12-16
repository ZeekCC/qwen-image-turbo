#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""横幅与道路护栏三类文生图 v5（默认 Qwen-Image-2.1 原版 Base 40 步，抬升 banner_text 至 40~50m + 5 视角 × 10 城市场景版）

提示词数据在 prompts/prompt_data_banner_guardrail.py（v5）：
  - people_banner     人员拉横幅检测（700 张：30~42m / 俯角 38°~46°；5 类航拍方向 × 10 类城市场景；4 × 175 四象限人幅配比）
  - banner_text       横幅及横幅文字识别（700 张：40~50m / 俯角 38°~46°；5 类航拍方向 × 10 类城市场景；14~22 字多行红白蓝 4 色）
  - guardrail_damage  道路护栏破损检测（700 张：沿用 v4 已验收的 22~36m 路侧中空斜俯拍 + 40% 水泥路多元场景）

默认输出 $DATA_ROOT/outputs/data_banner_guardrail_v5/（与旧版 data_banner_guardrail/ 及 v2/v3/v4 严格物理隔离），
**不写任何元数据**，断点续跑只看目标 PNG 是否已存在。

模型与采样策略：
  - base（默认）：读取 $MODEL_BASE（缺省 $DATA_ROOT/models/Qwen-Image-2.1），原版权重无 sample_sigmas，
    默认 --steps 40 --true-cfg-scale 1.0（不开 CFG、不传 negative_prompt）；
  - turbo（可选）：--variant turbo 读取 $MODEL，保持权重烘焙的 8 步调度与 CFG=1，隔离输出到
    data_banner_guardrail_v5_turbo/；
  - 分辨率原生以 1920×1088 渲染（对齐 32），裁去上下各 4 行 + 轻锐化导出 1920×1080 RGB PNG；全程 bf16（含 VAE）。

**VAE tiling 默认全程关闭**：避免默认 tile 在水泥/沥青路面与纯色横幅上留下 192px 等间距网格接缝。
OOM 时先清缓存原样重试一次，仍 OOM 则记 .fail 并在连续达 --max-oom 次时以退出码 42 让 supervisor 换卡。

用法：
    python scripts/gen_banner_guardrail.py --dry-run               # 看全量计划、多维配比统计与示例（不加载模型）
    python scripts/gen_banner_guardrail.py --dry-run --small       # 看 30 张试跑计划（每类前 10 张全维度覆盖）
    python scripts/gen_banner_guardrail.py --small                 # 试跑：每类 10 张，共 30 张 → data_banner_guardrail_v5_n10/
    python scripts/gen_banner_guardrail.py                         # 全量：每类 700 张，共 2100 张 → data_banner_guardrail_v5/
    python scripts/gen_banner_guardrail.py --task banner_text      # 只跑一类
    python scripts/gen_banner_guardrail.py --seed-salt 2           # 质检淘汰后换种子补图

多卡（推荐用 supervisor，动态挑卡、卡不够自动换卡、已出 PNG 自动跳过）：
    bash scripts/run_banner_guardrail.sh --small
    bash scripts/run_banner_guardrail.sh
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
from prompts import prompt_data_banner_guardrail as PD  # noqa: E402

load_env_local()

RENDER_SIZE = (1920, 1088)  # Qwen 尺寸需对齐 32；裁上下各 4 行
FINAL_SIZE = (1920, 1080)


# ---------------------------------------------------------------- 计划展开与配比报告

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def counts_for(small, count):
    """每类张数：--small 固定 10；--count 统一覆盖；默认 700。"""
    if small:
        return {task: PD.SMALL_COUNT for task in PD.TASKS}
    if count:
        return {task: count for task in PD.TASKS}
    return dict(PD.COUNTS)


def build_plan(task=None, counts=None, salt=0):
    """每类取前 N 条结构化独立提示词；文件编号与种子稳定，支持续跑和补图。"""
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
        n = sum(1 for x in items if x.get(key) == k)
        if n:
            parts.append(f"{labels[k]} {n}({n / total:.1%})")
    return "，".join(parts)


def report(plan):
    """打印每类张数、唯一提示词数以及关键业务维度的配比统计。"""
    for tname in PD.TASKS:
        items = [p for p in plan if p["task"] == tname]
        if not items:
            continue
        total = len(items)
        print(f"\n== {tname}｜{PD.TASK_NAMES[tname]}：{total} 张，"
              f"唯一提示词 {len({p['prompt'] for p in items})} 条")
        if tname == "people_banner":
            quad_labels = {
                "in_hand_publicity": "手持·常规拉横幅",
                "in_hand_protest": "手持·抗议拉横幅",
                "beside_fixed_publicity": "在旁(架子/贴墙)·宣传姿势",
                "beside_fixed_protest": "在旁(架子/贴墙)·抗议姿势",
            }
            print("   人幅关系：" + _fmt_dist(items, "hold_category", PD.HOLD_CATEGORIES, PD.HOLD_CATEGORY_LABELS))
            print("   四象限比：" + _fmt_dist(items, "quadrant", tuple(quad_labels), quad_labels))
            print("   细分形态：" + _fmt_dist(items, "submode", PD.PEOPLE_SUBMODES, PD.PEOPLE_SUBMODE_LABELS))
            print("   视角方向：" + _fmt_dist(items, "cam_view", PD.BANNER_CAM_VIEWS, PD.BANNER_CAM_VIEW_LABELS))
            print("   城市场景：" + _fmt_dist(items, "scene_type", PD.BANNER_SCENE_TYPES, PD.BANNER_SCENE_LABELS))
            print("   场景主题：" + _fmt_dist(items, "theme", PD.BANNER_THEMES, PD.BANNER_THEME_LABELS))
            print("   行数排版：" + _fmt_dist(items, "line_layout", PD.LINE_LAYOUTS, PD.LINE_LAYOUT_LABELS))
            print("   底色配比：" + _fmt_dist(items, "color_key", PD.COLOR_KEYS, PD.COLOR_LABELS))
        elif tname == "banner_text":
            print("   挂载方式：" + _fmt_dist(items, "mount_mode", PD.TEXT_MOUNT_MODES, PD.TEXT_MOUNT_LABELS))
            print("   视角方向：" + _fmt_dist(items, "cam_view", PD.BANNER_CAM_VIEWS, PD.BANNER_CAM_VIEW_LABELS))
            print("   城市场景：" + _fmt_dist(items, "scene_type", PD.BANNER_SCENE_TYPES, PD.BANNER_SCENE_LABELS))
            print("   场景主题：" + _fmt_dist(items, "theme", PD.BANNER_THEMES, PD.BANNER_THEME_LABELS))
            print("   行数排版：" + _fmt_dist(items, "line_layout", PD.LINE_LAYOUTS, PD.LINE_LAYOUT_LABELS))
            print("   底色配比：" + _fmt_dist(items, "color_key", PD.COLOR_KEYS, PD.COLOR_LABELS))
        elif tname == "guardrail_damage":
            print("   机位视角：" + _fmt_dist(items, "view_type", PD.GUARDRAIL_VIEWS, PD.GUARDRAIL_VIEW_LABELS))
            print("   路面材质：" + _fmt_dist(items, "road_type", PD.ROAD_TYPES, PD.ROAD_TYPE_LABELS))
            print("   护栏位置：" + _fmt_dist(
                items, "guardrail_pos", PD.GUARDRAIL_POSITIONS, PD.GUARDRAIL_POSITION_LABELS,
            ))
            print("   损坏规模：" + _fmt_dist(items, "damage_scope", PD.DAMAGE_SCOPES, PD.DAMAGE_SCOPE_LABELS))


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
    """base 必须显式传 num_inference_steps（默认 40、不开 CFG）；
    turbo 不传 steps / cfg（保持权重烘焙的 8 步调度与 CFG=1）；
    仅 true_cfg>1 才传 true_cfg_scale 与 negative_prompt。"""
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
    """与所有既有数据集及 v1/v2/v3/v4 旧目录严格隔离，base 与 turbo 之间也强制隔离。"""
    blocked = (
        "dataset_", "data_v3", "data_second_batch",
        "data_ai_studio", "data_fire_lane", "data_trash_overflow",
    )
    if any(part.startswith(blocked) for part in path.parts):
        sys.exit(f"拒绝写入 {path}：本任务只写 data_banner_guardrail_v5* 目录。")
    name = path.name
    if (
        name == "data_banner_guardrail"
        or name.startswith("data_banner_guardrail_n")
        or name == "data_banner_guardrail_v2"
        or name.startswith("data_banner_guardrail_v2_")
        or name == "data_banner_guardrail_v3"
        or name.startswith("data_banner_guardrail_v3_")
        or name == "data_banner_guardrail_v4"
        or name.startswith("data_banner_guardrail_v4_")
    ):
        sys.exit(f"拒绝写入 {path}：这是 v1/v2/v3/v4 旧批次目录，v5 必须写入 data_banner_guardrail_v5* 以免新旧图混写或误跳过。")
    if path.is_dir() and any(path.glob("metadata_shard*.jsonl")):
        sys.exit(f"拒绝写入 {path}：检测到其他版本的元数据文件，请使用独立输出目录。")
    if variant == "base" and name.startswith("data_banner_guardrail_v5_turbo"):
        sys.exit(f"拒绝写入 {path}：base 产物不能写进 turbo 目录。")
    if variant == "turbo" and (
        name == "data_banner_guardrail_v5" or name.startswith("data_banner_guardrail_v5_n")
    ):
        sys.exit(f"拒绝写入 {path}：turbo 产物必须与 base 隔离（默认 data_banner_guardrail_v5_turbo*）。")


def _print_samples(plan):
    for t in PD.TASKS:
        items = [p for p in plan if p["task"] == t]
        if not items:
            continue
        shown = items[:2]
        for s in shown:
            print(f"\n示例（{s['id']}）：")
            print(s["prompt"])


def main():
    ap = argparse.ArgumentParser(
        description="横幅与道路护栏三类文生图 v5（默认 Qwen-Image-2.1 Base 40 步，兼容 Turbo）")
    ap.add_argument("--variant", choices=("base", "turbo"), default="base",
                    help="base（默认）：原版 40 步、不开 CFG；turbo：沿用权重烘焙的 8 步调度、CFG=1")
    ap.add_argument("--model", default=None,
                    help="默认按 --variant 取 $MODEL_BASE（base）或 $MODEL（turbo）")
    ap.add_argument("--out", default=None,
                    help="默认 $DATA_ROOT/outputs/data_banner_guardrail_v5（turbo 为 data_banner_guardrail_v5_turbo）；"
                         "--small / --count 非 700 时自动追加 _nN")
    ap.add_argument("--steps", type=int, default=None,
                    help="base 默认 40（必须 >0）；turbo 默认 0（不传，保持权重烘焙 8 步调度）")
    ap.add_argument("--true-cfg-scale", type=float, default=1.0,
                    help=">1 才开 CFG，且必须同时给 --negative-prompt；每步计算量与显存都翻倍")
    ap.add_argument("--negative-prompt", default="", help="仅 --true-cfg-scale>1 时生效")
    ap.add_argument("--no-kv-cache", action="store_true",
                    help="不传 use_kv_cache（开 CFG 后若报 KV cache 相关错误可关）")
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--task", choices=PD.TASKS)
    ap.add_argument("--small", action="store_true",
                    help=f"试跑模式：每类生成 {PD.SMALL_COUNT} 张（全覆盖核心子维度），输出到独立目录")
    ap.add_argument("--count", type=int, default=0, help="覆盖每类张数（默认 700）")
    ap.add_argument("--limit", type=int, default=0, help="只跑计划里的前 N 张（调试用）")
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--seed-salt", type=int, default=0, help="质检淘汰补图时换种子")
    ap.add_argument("--vae-tiling", action="store_true",
                    help="默认关闭；开启后水泥/沥青路面与横幅可能出现等间距接缝，仅在显存确实不够时手动用")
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
    log_tag = "banner_guardrail_v5_turbo" if is_turbo else "banner_guardrail_v5_base"

    counts = counts_for(args.small, args.count)
    plan = build_plan(args.task, counts, args.seed_salt)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [p for i, p in enumerate(plan) if i % args.num_shards == args.shard]

    if args.out:
        out_root = Path(args.out).expanduser()
    else:
        dir_name = "data_banner_guardrail_v5_turbo" if is_turbo else "data_banner_guardrail_v5"
        out_root = Path(data_root()) / "outputs" / dir_name
        per_cls = counts[PD.TASKS[0]]
        if args.small or (args.count and per_cls != PD.PER_CLASS):
            out_root = out_root.with_name(f"{dir_name}_n{per_cls}")
    guard_out_dir(out_root, args.variant)

    if args.dry_run:
        report(plan)
        _print_samples(plan)
        print(f"\n计划合计 {len(plan)} 张")
        print(f"EXPECTED={len(plan)}")
        for t in PD.TASKS:
            print(f"EXPECTED_{t}={sum(1 for item in plan if item['task'] == t)}")
        print(f"OUT_DIR={out_root.as_posix()}")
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
        print("已按 --vae-tiling 开启 VAE tiling（注意：路面与横幅可能出现等间距接缝）", flush=True)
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
                # OOM 时只清缓存原样重试一次，绝不降级 tiling（避免网格接缝）；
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
