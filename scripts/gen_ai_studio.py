#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI Studio 五类无人机文生图（Qwen-Image-2.1-Turbo / Qwen-Image-2.1 原版，diffusers + torch_npu）

提示词数据在 prompts/prompt_data_ai_studio.py（模板与变量池原样取自 ai_studio_code.txt）：
钢刨花 200、森林空地 200、水面油花 400、高空作业佩戴安全带 250、高空作业未佩戴安全带 250、
水面垃圾 600，合计 1900 张。默认输出 outputs/data_ai_studio/（base 变体为 data_ai_studio_base/），
**不写任何元数据**，断点续跑只看目标 PNG 是否已存在。

分辨率与工作流（--workflow）：
  native1088（默认）直接以 1920×1088 渲染（尺寸需对齐 32），再裁去上下各 4 行得到 1920×1080，
      不做 2K 渲染 + 下采样；turbo 与 base 共用这一条。
  2k（仅 turbo）沿用 gen_v3.py 的 2K 下采样模式：2752×1536 渲染 → 中心微裁到 16:9（2731×1536）
      → Lanczos 下采样到 1920×1080 → 轻锐化。VAE 解码按 gen_v3 的兜底：加载前空闲显存 < 46GB
      预开 tiling；OOM 时开 tiling 后重试同一张。base 不支持 2k（1088p 峰值已 44GB，2K 必然 OOM）。
  两种工作流的产物目录强制隔离（2k 带 _2k 后缀），避免与 1088p 的图混在一起。
  --full-frame-decode（整图解码，彻底无接缝）：先预计算全部提示词嵌入存宿主内存，再把文本编码器
      移回 CPU（NPU 只留 DiT + VAE，省约 16GB），并强制关闭 VAE tiling——2K 的 4.2MP 解码因此
      不再需要分块。与 --vae-tiling 互斥；OOM 时只清缓存重试一次，仍 OOM 记 .fail 交给 supervisor 换卡。
全程 bf16（含 VAE）。

两个变体（--variant）：
  turbo（默认）权重 model_index.json 烘焙了 8 步 sample_sigmas，**不传 steps / cfg**，保持 CFG=1。
  base（原版 Qwen-Image-2.1）权重**没有** sample_sigmas，scheduler 走动态 shift，
      必须显式传 num_inference_steps；官方推荐 40 步、不开引导，
      所以默认 --steps 40 --true-cfg-scale 1.0（不传 true_cfg_scale / negative_prompt）。
      开 CFG 必须**同时**给 --true-cfg-scale>1 与 --negative-prompt：每步计算量翻倍、显存翻倍，
      耗时约为 turbo 的 10 倍；此时若 use_kv_cache 报错可加 --no-kv-cache。
      两个变体的提示词与种子完全一致（只换权重与采样参数），便于 A/B 对比；
      产物目录强制隔离：base 不写 data_ai_studio*，turbo 不写 data_ai_studio_base*。

**VAE tiling 默认全程关闭**：Qwen VAE 的 enable_tiling 不收参数，走默认 tile 256 / stride 192，
重叠只有 64px，在水面这类平滑渐变上会留下 192px 等间距的横竖接缝（实测确认）。
因此 OOM 时不再降级 tiling 出图：先清缓存原样重试一次，仍 OOM 就记 .fail 并让 supervisor 换卡。
只有显式传 --vae-tiling 才开 tiling，且会把重叠拉大到 256px 以减轻接缝。

用法：
    python scripts/gen_ai_studio.py --dry-run    # 只看计划与示例提示词（不加载模型）
    python scripts/gen_ai_studio.py --small      # 小批量：每类 10 张，共 60 张 → data_ai_studio_n10/
    python scripts/gen_ai_studio.py              # 全量：按 JSON 的 count，共 1900 张
    python scripts/gen_ai_studio.py --task water_oil
    python scripts/gen_ai_studio.py --seed-salt 2   # 质检淘汰后换种子补图
    # 原版 Qwen-Image-2.1：40 步、不开 CFG，产物 → data_ai_studio_base/
    python scripts/gen_ai_studio.py --variant base --small
    # 原版 + CFG（显存与耗时都翻倍，必须给负向提示词）
    python scripts/gen_ai_studio.py --variant base --true-cfg-scale 4.0 \
        --negative-prompt "无人机、航拍器、水印、CG渲染、模糊"
    # turbo 的 2K 下采样工作流（仅 turbo），产物 → data_ai_studio_2k/
    python scripts/gen_ai_studio.py --workflow 2k --task water_oil --small
    # 2K 整图解码（无网格接缝）：预计算提示词嵌入 + 文本编码器移回 CPU
    python scripts/gen_ai_studio.py --workflow 2k --task water_oil --small --full-frame-decode

多卡（推荐用 supervisor，动态挑卡、卡不够自动换卡、已出 PNG 自动跳过）：
    bash scripts/run_ai_studio.sh --small
    bash scripts/run_ai_studio.sh --variant base --small

--dynamic 队列认领模式（run_ai_studio.sh 内部使用，也可手动多开）：
    遍历完整计划，每张图三态：.png 已存在 → 跳过；.lck 存在 → 他人在跑 → 跳过；
    否则原子抢锁 → 生成 → 临时文件 rename 成 PNG → 删锁。失败写 .fail 标记；
    连续 OOM 超过 --max-oom 次以退出码 42 退出，让 supervisor 换一张显存充裕的卡。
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
from prompts import prompt_data_ai_studio as PD  # noqa: E402

load_env_local()

RENDER_SIZE = (1920, 1088)  # native1088：Qwen 尺寸需对齐 32；裁上下各 4 行
FINAL_SIZE = (1920, 1080)
RENDER_SIZE_2K = (2752, 1536)  # 2k 工作流：官方 2K 16:9 预设（仅 turbo）
TILING_PRECHECK_GB = 46  # 2k：加载前空闲显存低于此值就预开 VAE tiling（沿用 gen_v3）


# ---------------------------------------------------------------- 计划展开

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def counts_for(small, count):
    """每类张数：--small 固定 10；--count 统一覆盖；默认取 JSON 的 count。"""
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
            prompts = PD.build_prompts(tname, counts[tname])
        except ValueError as exc:
            sys.exit(str(exc))
        for seq, prompt in enumerate(prompts, 1):
            plan.append({"task": tname, "prompt": prompt, "seed": _seed_of(prompt, salt),
                         "id": f"{tname}_{seq:04d}"})
    return plan


def report(plan):
    """打印每类张数与唯一提示词数量。"""
    for tname in PD.TASKS:
        items = [p for p in plan if p["task"] == tname]
        if not items:
            continue
        print(f"\n== {tname}｜{PD.TASK_NAMES[tname]}：{len(items)} 张，"
              f"唯一提示词 {len({p['prompt'] for p in items})} 条")


# ---------------------------------------------------------------- 模型

def enable_vae_tiling(pipe, tile_size=512, stride=256, manual_override=True):
    """开启 VAE tiling。

    Qwen 的 AutoencoderKLQwenImage21.enable_tiling() 不收参数，走默认 tile 256 / stride 192，
    重叠仅 64px，会在平滑渐变上留下 192px 等间距接缝。
    native1088（manual_override=True）：带参调用失败后手动覆盖四个 tile 属性，把重叠拉大。
    2k（manual_override=False）：沿用 gen_v3.py 的做法，带参失败就退回无参默认配置，
    不做手动覆盖——2K 下显存很紧，放大 tile 容易在解码阶段再次 OOM。
    """
    vae = getattr(pipe, "vae", None)
    if vae is None:
        return False
    kwargs = {"tile_sample_min_size": tile_size}
    if manual_override:
        kwargs["tile_sample_stride_size"] = stride
    try:
        vae.enable_tiling(**kwargs)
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
    if not manual_override:
        print("VAE tiling：沿用 gen_v3 的 2K 默认 tile/stride（不做手动覆盖）", flush=True)
        return True
    for key, val in (("tile_sample_min_size", tile_size),
                     ("tile_sample_stride_size", stride),
                     ("tile_latent_min_size", tile_size // 8),
                     ("tile_latent_stride_size", stride // 8)):
        if hasattr(vae, key):
            setattr(vae, key, val)
    print(f"VAE tiling：tile={tile_size} stride={stride}（重叠 {tile_size - stride}px）", flush=True)
    return True


def load_pipeline(model, device, vae_tiling, tile_size, tile_stride, manual_override=True):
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
        enable_vae_tiling(pipe, tile_size, tile_stride, manual_override)
    return pipe, torch


def is_oom(exc):
    """宽松匹配：昇腾 OOM 常见 'Out of memory' / 'HBM has not enough space' / 'failed to alloc'。

    误判的代价只是清缓存多试一次；漏判的代价是绕过换卡逻辑、整批失败。
    """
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


_ENCODE_DIAG_DONE = False


def _describe_encode(fn, out):
    """把 encode_prompt 的签名与返回结构写成人能看的字符串（排查用）。"""
    import inspect

    items = out if isinstance(out, (tuple, list)) else [out]
    parts = []
    for i, item in enumerate(items):
        shape = getattr(item, "shape", None)
        parts.append(f"[{i}] {type(item).__name__}"
                     + (f" shape={tuple(shape)}" if shape is not None else ""))
    return f"签名 {inspect.signature(fn)}｜返回 {type(out).__name__} len={len(items)}：" \
           + "，".join(parts)


def encode_one(pipe, torch, device, text):
    """用 pipeline 自带的 encode_prompt 编码一条文本，产物搬回 CPU 存放。

    返回 (prompt_embeds, prompt_embeds_mask)，按形状从返回值里挑（见下方注释）。
    """
    import inspect

    fn = getattr(pipe, "encode_prompt", None)
    if fn is None:
        sys.exit("当前 pipeline 没有 encode_prompt，无法预计算提示词嵌入（--full-frame-decode 不可用）")
    params = inspect.signature(fn).parameters
    kwargs = {}
    if "device" in params:
        kwargs["device"] = device
    if "num_images_per_prompt" in params:
        kwargs["num_images_per_prompt"] = 1
    with torch.no_grad():
        out = fn(text, **kwargs)
    if not isinstance(out, (tuple, list)):
        sys.exit(f"encode_prompt 返回值不是元组：{type(out).__name__}｜{_describe_encode(fn, out)}")
    # 实测 diffusers 0.41.0 返回 3 元组 (prompt_embeds, image_pad_mask, prompt_embeds_mask)：
    # 文生图没有条件图像，第 2 项是 None，真正的文本 mask 在第 3 项。所以不按固定下标取，
    # 改成按形状挑：embeds = 第一个 3 维张量；mask = 第一个末维等于序列长度的 2 维张量。
    embeds = next((t for t in out if torch.is_tensor(t) and t.ndim == 3), None)
    if embeds is None:
        sys.exit("encode_prompt 没有返回 3 维的 prompt_embeds｜" + _describe_encode(fn, out))
    seq = embeds.shape[1]
    mask = next((t for t in out if torch.is_tensor(t) and t.ndim == 2 and t.shape[-1] == seq), None)
    if mask is None:
        sys.exit("encode_prompt 没有返回与序列长度匹配的 2 维 prompt_embeds_mask｜"
                 + _describe_encode(fn, out))
    global _ENCODE_DIAG_DONE
    if not _ENCODE_DIAG_DONE:
        _ENCODE_DIAG_DONE = True
        print(f"encode_prompt 签名：{inspect.signature(fn)}", flush=True)
        print(f"encode_prompt 返回：{_describe_encode(fn, out)}", flush=True)
    return embeds.detach().to("cpu"), mask.detach().to("cpu")


def precompute_prompt_embeds(pipe, torch, device, plan, negative_prompt="", need_negative=False):
    """把计划里所有提示词先编码好，产物放宿主内存（按 id 返回）。

    之后把文本编码器移回 CPU，NPU 上只留 DiT + VAE，省出约 16GB 给 2K 整图解码 / base 的 CFG。
    """
    result = {}
    total = 0
    for i, item in enumerate(plan, 1):
        embeds, mask = encode_one(pipe, torch, device, item["prompt"])
        entry = {"embeds": embeds, "mask": mask}
        if need_negative:
            neg_embeds, neg_mask = encode_one(pipe, torch, device, negative_prompt)
            entry["neg_embeds"] = neg_embeds
            entry["neg_mask"] = neg_mask
        result[item["id"]] = entry
        total += sum(t.numel() * t.element_size() for t in entry.values() if torch.is_tensor(t))
        if i == 1:
            shapes = {k: tuple(t.shape) for k, t in entry.items()}
            print(f"提示词嵌入形状（首条）：{shapes}", flush=True)
        if i % 50 == 0 or i == len(plan):
            print(f"  提示词编码 {i}/{len(plan)}，累计 {total / 1024**3:.2f}GB（宿主内存）", flush=True)
    return result


def generate(pipe, torch, item, extra, steps=0, true_cfg=1.0, negative_prompt="",
             render_size=RENDER_SIZE, embeds=None, device="npu:0"):
    """turbo 不传 steps / cfg（保持权重烘焙的 8 步调度与 CFG=1）；
    base 必须显式传 num_inference_steps（权重没有 sample_sigmas）；
    只有 true_cfg>1 才传 true_cfg_scale 与 negative_prompt（CFG 的负向分支）；
    embeds 非空时改传预计算的 prompt_embeds（文本编码器已移回 CPU）。"""
    kwargs = dict(extra)
    if steps > 0:
        kwargs["num_inference_steps"] = steps
    if true_cfg > 1.0:
        kwargs["true_cfg_scale"] = true_cfg
    if embeds is not None:
        kwargs["prompt_embeds"] = embeds["embeds"].to(device)
        kwargs["prompt_embeds_mask"] = embeds["mask"].to(device)
        if true_cfg > 1.0:
            if "neg_embeds" not in embeds:
                sys.exit("开了 CFG 但预计算时没有负向嵌入，无法生成")
            kwargs["negative_prompt_embeds"] = embeds["neg_embeds"].to(device)
            kwargs["negative_prompt_embeds_mask"] = embeds["neg_mask"].to(device)
    elif true_cfg > 1.0:
        kwargs["negative_prompt"] = negative_prompt
    gen = torch.Generator(device="cpu").manual_seed(item["seed"])
    call = {"width": render_size[0], "height": render_size[1], "generator": gen, **kwargs}
    if embeds is None:
        call["prompt"] = item["prompt"]
    return pipe(**call).images[0]


def probe_free_hbm_gb():
    """**加载权重之前**的空闲显存（GB）；无 NPU 或读不到返回 None。仅用于日志留痕。"""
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
    """每张图后的显存附注：本进程峰值分配与设备空闲（GB），用于实测标定阈值。"""
    try:
        import torch
        import torch_npu  # noqa: F401
        peak = torch.npu.max_memory_allocated() / 1024**3
        free_b, _ = torch.npu.mem_get_info()
        return f" 峰值分配{peak:.1f}GB 设备空闲{free_b / 1024**3:.1f}GB"
    except Exception:
        return ""


# ---------------------------------------------------------------- 导出

def export_native_image(image):
    """native1088：原生 1920×1088 结果仅裁去上下各 4 行，不缩放；裁后做轻量锐化。"""
    from PIL import Image, ImageFilter

    if image.size != RENDER_SIZE:
        raise ValueError(f"模型返回尺寸 {image.size}，预期 {RENDER_SIZE}")
    image = image.convert("RGB")
    top = (RENDER_SIZE[1] - FINAL_SIZE[1]) // 2
    image = image.crop((0, top, FINAL_SIZE[0], top + FINAL_SIZE[1]))
    return image.filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=3))


def export_2k_image(image):
    """2k：2752×1536 → 中心微裁到 16:9（2731×1536）→ Lanczos 下采样到 1920×1080 → 轻锐化。

    与 gen_v3.export_image 完全一致（VAE 输出可能是 RGBA，先转 RGB）。
    """
    from PIL import Image, ImageFilter

    if image.size != RENDER_SIZE_2K:
        raise ValueError(f"模型返回尺寸 {image.size}，预期 {RENDER_SIZE_2K}")
    if image.mode != "RGB":
        image = image.convert("RGB")
    w, h = image.size
    tw, th = FINAL_SIZE
    nw = int(round(h * tw / th))  # 2752x1536 → 裁到 2731x1536，去掉 21px
    if 0 < nw < w:
        left = (w - nw) // 2
        image = image.crop((left, 0, left + nw, h))
    return image.resize(FINAL_SIZE, Image.LANCZOS).filter(
        ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=3))


def export_image(image, workflow):
    return export_2k_image(image) if workflow == "2k" else export_native_image(image)


# ---------------------------------------------------------------- 主流程

def guard_out_dir(path, variant, workflow):
    """本任务必须与既有数据集隔离，避免新旧提示词的图混在一起；
    base 与 turbo 之间、2k 与 native1088 之间也强制隔离。"""
    blocked = ("dataset_", "data_v3", "data_second_batch", "data_banner_guardrail")
    if any(part.startswith(blocked) for part in path.parts):
        sys.exit(f"拒绝写入 {path}：本任务只写 data_ai_studio* 目录。")
    if path.is_dir() and any(path.glob("metadata_shard*.jsonl")):
        sys.exit(f"拒绝写入 {path}：检测到其他版本的元数据文件，请使用独立输出目录。")
    name = path.name
    if not name.startswith("data_ai_studio"):
        return  # 自定义目录名不做变体/工作流校验
    is_base_dir = "_base" in name
    is_2k_dir = "_2k" in name
    if variant == "base" and not is_base_dir:
        sys.exit(f"拒绝写入 {path}：base 产物必须与 turbo 隔离（默认 data_ai_studio_base*）。")
    if variant == "turbo" and is_base_dir:
        sys.exit(f"拒绝写入 {path}：turbo 产物不能写进 base 目录。")
    if workflow == "2k" and not is_2k_dir:
        sys.exit(f"拒绝写入 {path}：2k 产物必须与 1088p 隔离（默认 data_ai_studio_2k*）。")
    if workflow != "2k" and is_2k_dir:
        sys.exit(f"拒绝写入 {path}：1088p 产物不能写进 2k 目录。")


def main():
    ap = argparse.ArgumentParser(
        description="AI Studio 五类无人机文生图（Qwen-Image-2.1-Turbo / Qwen-Image-2.1 原版）")
    ap.add_argument("--variant", choices=("turbo", "base"), default="turbo",
                    help="turbo：沿用权重烘焙的 8 步调度；base：原版，默认 40 步、不开 CFG")
    ap.add_argument("--workflow", choices=("native1088", "2k"), default="native1088",
                    help="native1088：1920×1088 裁成 1080（默认）；"
                         "2k：2752×1536 中心微裁 + Lanczos 下采样到 1080（仅 turbo，沿用 gen_v3）")
    ap.add_argument("--model", default=None,
                    help="默认按 --variant 取 $MODEL（turbo）或 $MODEL_BASE（base）")
    ap.add_argument("--out", default=None,
                    help="默认 $DATA_ROOT/outputs/data_ai_studio（base 加 _base、2k 加 _2k）；"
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
    ap.add_argument("--small", action="store_true", help=f"小批量：每类 {PD.SMALL_COUNT} 张，输出到独立目录")
    ap.add_argument("--count", type=int, default=0, help="统一覆盖每类张数（默认按 JSON 的 count）")
    ap.add_argument("--limit", type=int, default=0, help="只跑计划里的前 N 张（调试用）")
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--seed-salt", type=int, default=0, help="质检淘汰补图时换种子")
    ap.add_argument("--vae-tiling", action="store_true",
                    help="native1088 默认关闭（接缝不可接受）；2k 在加载前空闲显存 < 46GB 时自动预开")
    ap.add_argument("--full-frame-decode", action="store_true",
                    help="整图解码（彻底无接缝）：先预计算全部提示词嵌入，再把文本编码器移回 CPU"
                         "（省约 16GB），并强制关闭 VAE tiling；与 --vae-tiling 互斥")
    ap.add_argument("--tile-size", type=int, default=0,
                    help="默认 native1088=512 / 2k=1024（沿用 gen_v3）")
    ap.add_argument("--tile-stride", type=int, default=0,
                    help="默认 native1088=256（重叠 256px）；2k 不做手动覆盖，此参数不生效")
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
    is_2k = args.workflow == "2k"
    if is_2k and is_base:
        sys.exit("--workflow 2k 只支持 turbo：base 在 1088p 峰值已约 44GB，2K（16512 latent token）"
                 "必然 OOM，且超出原版 scheduler 的 max_image_seq_len=8192。")
    if args.full_frame_decode and args.vae_tiling:
        sys.exit("--full-frame-decode 与 --vae-tiling 互斥：整图解码就是要彻底去掉分块接缝")
    model = args.model or (base_model() if is_base else default_model())
    steps = args.steps if args.steps is not None else (40 if is_base else 0)
    if steps < 0:
        sys.exit("--steps 不能为负")
    if args.true_cfg_scale > 1.0 and not args.negative_prompt.strip():
        sys.exit("--true-cfg-scale>1 必须同时给 --negative-prompt，否则 CFG 没有负向分支")
    render_size = RENDER_SIZE_2K if is_2k else RENDER_SIZE
    tile_size = args.tile_size or (1024 if is_2k else 512)
    tile_stride = args.tile_stride or 256
    log_tag = "ai_studio" + ("_base" if is_base else "") + ("_2k" if is_2k else "")

    counts = counts_for(args.small, args.count)
    plan = build_plan(args.task, counts, args.seed_salt)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [p for i, p in enumerate(plan) if i % args.num_shards == args.shard]

    if args.out:
        out_root = Path(args.out).expanduser()
    else:
        dir_name = "data_ai_studio" + ("_base" if is_base else "") + ("_2k" if is_2k else "")
        out_root = Path(data_root()) / "outputs" / dir_name
        uniform = args.small or args.count
        if uniform:
            out_root = out_root.with_name(f"{dir_name}_n{counts[PD.TASKS[0]]}")
    guard_out_dir(out_root, args.variant, args.workflow)

    if args.dry_run:
        report(plan)
        for t in PD.TASKS:
            items = [p for p in plan if p["task"] == t]
            if items:
                print(f"\n示例（{items[0]['id']}）：")
                print(items[0]["prompt"])
        print(f"\n计划合计 {len(plan)} 张")
        print(f"EXPECTED={len(plan)}")
        for t in PD.TASKS:
            print(f"EXPECTED_{t}={sum(1 for item in plan if item['task'] == t)}")
        print(f"OUT_DIR={out_root}")
        print(f"VARIANT={args.variant}")
        print(f"WORKFLOW={args.workflow}")
        print(f"LOG_TAG={log_tag}")
        print(f"MODEL={model}")
        print(f"STEPS={steps}")
        print(f"TRUE_CFG={args.true_cfg_scale}")
        print(f"FULL_FRAME={1 if args.full_frame_decode else 0}")
        return

    if not Path(model).expanduser().is_dir():
        sys.exit(f"模型目录不存在：{model}（需要 diffusers 目录格式）")
    out_root.mkdir(parents=True, exist_ok=True)

    # native1088 不预开 tiling：接缝比 OOM 更不可接受，卡上有没有别人的任务由 supervisor 的
    # SKIP_IF_USED_MB 决定；真 OOM 时清缓存重试一次，仍不行就记 .fail 让 supervisor 换卡。
    # 2k 沿用 gen_v3：加载前空闲显存 < 46GB 就预开 tiling（4.2MP 的 VAE 解码会 OOM）。
    # --full-frame-decode：预计算提示词嵌入 + 文本编码器移回 CPU 腾出约 16GB，全程不开 tiling。
    pre_tiling = bool(args.vae_tiling)
    free_gb = probe_free_hbm_gb()
    if free_gb is not None:
        print(f"加载前空闲显存 {free_gb:.0f}GB", flush=True)
    if (is_2k and not pre_tiling and not args.full_frame_decode
            and free_gb is not None and free_gb < TILING_PRECHECK_GB):
        pre_tiling = True
        print(f"加载前空闲显存 {free_gb:.0f}GB < {TILING_PRECHECK_GB}GB，预开 VAE tiling"
              "（质检留意网格接缝）", flush=True)
    if pre_tiling and not is_2k:
        print("已按 --vae-tiling 开启 VAE tiling（注意：平滑水面会出现等间距接缝）", flush=True)
    sampling = f"steps={steps or '权重烘焙调度'} true_cfg={args.true_cfg_scale}"
    print(f"变体 {args.variant}｜工作流 {args.workflow}（渲染 {render_size[0]}×{render_size[1]}）"
          f"｜模型 {model}｜{sampling}", flush=True)

    pipe, torch = load_pipeline(model, args.device, pre_tiling, tile_size, tile_stride,
                                manual_override=not is_2k)
    extra = call_kwargs(pipe, use_kv_cache=not args.no_kv_cache)
    tiling_on = pre_tiling

    embeds_map = None
    if args.full_frame_decode:
        need_negative = args.true_cfg_scale > 1.0
        print(f"整图解码：预计算 {len(plan)} 条提示词嵌入"
              f"{'（含负向）' if need_negative else ''}…", flush=True)
        embeds_map = precompute_prompt_embeds(pipe, torch, args.device, plan,
                                             args.negative_prompt, need_negative)
        pipe.text_encoder.to("cpu")
        try:
            torch.npu.empty_cache()
        except Exception:
            pass
        free_after = probe_free_hbm_gb()
        msg = "文本编码器已移回 CPU，NPU 上只留 DiT + VAE"
        if free_after is not None:
            msg += f"；当前空闲显存 {free_after:.1f}GB"
        print(msg, flush=True)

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
        emb = embeds_map.get(item["id"]) if embeds_map else None
        try:
            try:
                image = generate(pipe, torch, item, extra, steps, args.true_cfg_scale,
                                 args.negative_prompt, render_size, emb, args.device)
            except Exception as exc:
                if not is_oom(exc):
                    raise
                try:
                    torch.npu.empty_cache()
                except Exception:
                    pass
                if args.full_frame_decode:
                    # 整图解码：绝不开 tiling（接缝不可接受），清缓存原样重试一次，
                    # 仍 OOM 就记 .fail 让 supervisor 换一张显存更充裕的卡。
                    print(f'  [{item["id"]}] 显存不足，清缓存后原样重试'
                          "（整图解码，不开 tiling）", flush=True)
                    image = generate(pipe, torch, item, extra, steps, args.true_cfg_scale,
                                     args.negative_prompt, render_size, emb, args.device)
                elif is_2k:
                    # 2k 沿用 gen_v3：4.2MP 的 VAE 解码 OOM 时开 tiling 后重试同一张
                    if tiling_on:
                        raise
                    print(f'  [{item["id"]}] 显存不足，开启 VAE tiling 后重试'
                          "（质检留意网格接缝）", flush=True)
                    tiling_on = enable_vae_tiling(pipe, tile_size, tile_stride,
                                                   manual_override=False)
                    image = generate(pipe, torch, item, extra, steps, args.true_cfg_scale,
                                     args.negative_prompt, render_size, emb, args.device)
                else:
                    # native1088：只清缓存原样重试一次，绝不降级 tiling（接缝不可接受）；
                    # 仍 OOM 就抛出去记 .fail，交给 supervisor 换一张显存充裕的卡。
                    print(f'  [{item["id"]}] 显存不足，清缓存后原样重试'
                          "（不开 tiling，避免接缝）", flush=True)
                    image = generate(pipe, torch, item, extra, steps, args.true_cfg_scale,
                                     args.negative_prompt, render_size, emb, args.device)
            export_image(image, args.workflow).save(tmp, format="PNG")  # 扩展名不是 .png，必须显式指定格式
            os.replace(tmp, dest)  # 原子落盘，杜绝半写 PNG
            oom_streak = 0
        except Exception as exc:
            fail += 1
            try:
                tmp.unlink()  # 清掉可能残留的半截临时文件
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
