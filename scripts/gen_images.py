#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Qwen-Image-2.1-Turbo 批量出图（diffusers + torch_npu，不依赖 ComfyUI）

提示词数据在 prompts/skeleton_data.py（机位 × 光照 × 骨架 × 属性 × 尺度），本脚本负责
展开计划 → 2K 渲染 → 下采样导出交付尺寸 → 元数据 → 质检。

看计划（不跑模型）：
    python scripts/gen_images.py --dry-run
    python scripts/gen_images.py --dry-run --small
    python scripts/gen_images.py --dry-run --task A

正式跑（一卡一进程，由 run_batch.sh 分配卡）：
    ASCEND_RT_VISIBLE_DEVICES=4 python scripts/gen_images.py --num-shards 2 --shard 0

【为什么不在 1K 直接出图】
Turbo 的 8 步 sigma 表是烘焙在权重里的，蒸馏目标分布是官方 2K（约 4.2 MP）档。
直接在 1024/1088 这类 1K 档出图属于分布外推理：token 数从 1.6 万掉到 4 千，
8 步走不完信息量，残差噪声和 latent patch 的网格纹理留在图上，经 16 倍 VAE 解码后
放大成"糊 + 噪点 + 条带"。本脚本的做法是：**始终在 2K 预设上采样**（2752×1536 等），
再用 Lanczos 下采样到交付尺寸（默认 1920×1080）。四个像素合一个，噪声被平均掉，
2K 的高频细节保留下来，1K 交付尺寸反而比原生 1K 更锐。

另外三个会造成条带的坑，代码里已经堵住：
1. VAE tiling 接缝 → 默认关闭，显存不够才开，且可指定更大的 tile；
2. fp16 VAE 溢出 → 全程 bf16；
3. 手动传 steps / CFG → 破坏烘焙 sigma 表，默认不传。
"""

import argparse
import csv
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 让 prompts 可导入
from env_local import default_model, default_out, load_env_local  # noqa: E402
from prompts import skeleton_data as SK  # noqa: E402

load_env_local()

# 官方 2K 预设（2704 边 ~2752 边，总面积 4.2~4.3 MP），全部是 32 的倍数
OFFICIAL_SIZES = {
    "16:9": (2752, 1536),
    "4:3": (2400, 1792),
    "3:2": (2528, 1696),
    "1:1": (2048, 2048),
}
DEFAULT_RENDER = "16:9"
DEFAULT_EXPORT = "1920x1080"
MINI_PER_CLASS = 110  # 小批量验收：每类 110 张，三类 330 张


# ---------------------------------------------------------------- 计划展开

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def evenly_pick(seq, n):
    """从组合列表里均匀取 n 个（索引等间距）。

    组合列表的顺序是 骨架 → 属性 → 机位 → 光照，等间距抽样等价于在四个维度上
    均匀铺开，保证每个骨架 / 属性 / 机位 / 光照都被覆盖到。
    """
    if n >= len(seq):
        return list(seq)
    if n == 1:
        return [seq[0]]
    idxs = [int(round(i * (len(seq) - 1) / (n - 1))) for i in range(n)]
    return [seq[i] for i in idxs]


def split_by_weight(weights, total):
    """按骨架权重把 total 张分到各骨架，保证每个骨架至少 1 张、合计恰为 total。

    权重 1.0 的骨架（应急车道 / 硬路肩 / 港湾停车带）拿到的张数约是 0.45 权重的两倍多，
    这是"目标主要落在路肩上"这条要求的落地点；要改比例只改 SKELETON_WEIGHTS。
    """
    n = len(weights)
    if total <= 0:
        return [0] * n
    if total < n:
        out = [0] * n
        for i in sorted(range(n), key=lambda i: -weights[i])[:total]:
            out[i] = 1
        return out

    base = [1] * n
    rest = total - n
    scale = sum(weights)
    raw = [rest * w / scale for w in weights]
    for i, value in enumerate(raw):
        base[i] += int(value)
    left = total - sum(base)
    order = sorted(range(n), key=lambda i: base[i] - (1 + raw[i]))  # 余数大的先补
    for i in order[:left]:
        base[i] += 1
    return base


def build_prompt(cam, body, scale, light):
    """固定顺序拼提示词：机位 → 骨架 → 尺度 → 光照 → 成像质量 → 风格。"""
    return "，".join([cam, body, scale, light, SK.IMAGING, SK.STYLE])


def build_plan(task=None, per_class=SK.PER_CLASS_DEFAULT, seed_salt=0):
    """三类各自展开 骨架 × 属性 × 数量 × 机位 × 光照，再按权重分到各骨架、等间距抽样。

    不再区分正 / 难负 / 普通负 —— 三类都是"目标存在"图，类别即标签。
    """
    plan = []
    for tname in SK.TASKS:
        if task and tname != task:
            continue
        skeletons = SK.SKELETONS[tname]
        attrs = SK.ATTRIBUTES[tname]
        scales = SK.SCALES[tname]
        counts = SK.COUNTS[tname]
        total = SK.combo_count(tname)
        if per_class > total:
            sys.exit(f"{tname} 组合数 {total} 小于每类目标 {per_class}：需要增加骨架 / 属性 / 数量 / 机位 / 光照")

        quotas = split_by_weight(SK.SKELETON_WEIGHTS[tname], per_class)
        seq = 0
        for si, (skel, quota) in enumerate(zip(skeletons, quotas)):
            if quota <= 0:
                continue
            combos = []
            # 每个骨架给轴起点加一个偏移（si）：小批量预览时（每骨架只抽 1~2 张）
            # 不同骨架会落在不同的属性 / 机位 / 光照上，不会被"永远取第一个组合"压成两三个取值。
            for ai_ in range(len(attrs)):
                ai = (ai_ + si) % len(attrs)
                attr = attrs[ai]
                for cnt_ in range(len(counts)):
                    cnt = counts[(cnt_ + si) % len(counts)]
                    # 多目标时的相对位置轮换两种写法（一前一后 / 并排），避免整批只用一种
                    n_sep = len(SK.SEPARATIONS.get(tname, {}).get(cnt, [""]))
                    body = skel.replace("{tgt}", SK.render_target(tname, attr, cnt, (si + ai) % n_sep))
                    for ci_ in range(len(SK.CAMERAS)):
                        ci = (ci_ + si * 3) % len(SK.CAMERAS)
                        for li_ in range(len(SK.LIGHTS)):
                            li = (li_ + si * 5) % len(SK.LIGHTS)
                            combos.append({
                                "task": tname,
                                "scene_id": f"{tname}-{si + 1:02d}",
                                "lane": SK.LANE_TAGS[tname][si],
                                "skeleton": si,
                                "attr": ai,
                                "count": cnt,
                                "camera": ci,
                                "cam_tag": SK.CAMERA_TAGS[ci],
                                "light": li,
                                "night": li >= SK.NIGHT_FROM,
                                "pool": "night" if li >= SK.NIGHT_FROM else "day",
                                "scale": scales[ci],
                                "light_text": SK.LIGHTS[li],
                                "prompt": build_prompt(SK.CAMERAS[ci], body, scales[ci], SK.LIGHTS[li]),
                            })
            if quota > len(combos):
                sys.exit(f"{tname}-{si + 1:02d} 只有 {len(combos)} 个组合，不足以支撑配额 {quota}")
            for item in evenly_pick(combos, quota):
                seq += 1
                item["id"] = f"{tname}_{seq:04d}"
                item["task_name"] = SK.TASK_NAMES[tname]
                item["target"] = SK.TASK_TARGET[tname]
                item["seed"] = _seed_of(tname, item["skeleton"], item["attr"], item["count"],
                                        item["camera"], item["light"], seed_salt)
                plan.append(item)
    return plan


def report_plan(plan):
    """打印每个任务的组合数、实际张数与每个维度的覆盖情况（抽样是否均衡）。"""
    for tname in SK.TASKS:
        items = [p for p in plan if p["task"] == tname]
        if not items:
            continue
        print(f"\n== {tname}｜{SK.TASK_NAMES[tname]} ==")
        print(f"   组合总数 {SK.combo_count(tname)}，本次 {len(items)} 张，"
              f"唯一提示词 {len({p['prompt'] for p in items})} 条")
        for key, label, size in (("skeleton", "骨架", len(SK.SKELETONS[tname])),
                                 ("attr", "属性", len(SK.ATTRIBUTES[tname])),
                                 ("count", "数量", len(SK.COUNTS[tname])),
                                 ("camera", "机位", len(SK.CAMERAS)),
                                 ("light", "光照", len(SK.LIGHTS))):
            counts = {}
            for p in items:
                counts[p[key]] = counts.get(p[key], 0) + 1
            print(f"   {label} {len(counts)}/{size} 个取值被用到，每个 {min(counts.values())}~{max(counts.values())} 张")
        lanes = {}
        for p in items:
            lanes[p["lane"]] = lanes.get(p["lane"], 0) + 1
        lane_text = "，".join(f"{k} {v} 张（{v / len(items):.0%}）"
                             for k, v in sorted(lanes.items(), key=lambda kv: -kv[1]))
        print(f"   位置：{lane_text}")
        night = sum(1 for p in items if p["night"])
        print(f"   夜间 {night} 张（{night / len(items):.1%}）")
        high = sum(1 for p in items if p["camera"] >= 7)
        print(f"   机位 ≥150m {high} 张（{high / len(items):.0%}），其余 ≤120m")


# ---------------------------------------------------------------- 模型

def parse_size(text):
    w, h = text.lower().split("x")
    return int(w), int(h)


def parse_render(text):
    if text in OFFICIAL_SIZES:
        return OFFICIAL_SIZES[text]
    return parse_size(text)


def load_pipeline(model_dir, device, dtype_name, vae_tiling, tile_size, offload):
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

    # VAE 解码一律 bf16（fp16 在高动态范围处会溢出，表现为条带与坏块）
    vae = getattr(pipe, "vae", None)
    if vae is not None:
        try:
            vae.to(dtype)
        except Exception as exc:
            print(f"VAE 转 bf16 失败，忽略：{exc}")

    if vae_tiling:
        # tiling 会在块边界留接缝（细看是网格状条纹）。默认不开，卡上显存不够时才开；
        # AutoencoderKLQwenImage21 的 enable_tiling() 不接受参数，helper 里已兼容两种签名。
        enable_vae_tiling(pipe, tile_size or 1024)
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


def enable_vae_tiling(pipe, tile_size=1024):
    """按需打开 VAE tiling。

    不同 diffusers 版本的 VAE 类签名不一样：AutoencoderKL 收 tile_sample_min_size，
    而 AutoencoderKLQwenImage21 的 enable_tiling() 不收参数（tile 尺寸写死在配置里）。
    这里按"带参数 → 不带参数"依次尝试，避免直接 TypeError 把 OOM 恢复流程打断。
    """
    vae = getattr(pipe, "vae", None)
    if vae is None:
        return False
    if getattr(vae, "_gaoang_tiling", False):
        return True
    for kwargs, desc in (({"tile_sample_min_size": tile_size}, f"tile={tile_size}"), ({}, "默认参数")):
        try:
            vae.enable_tiling(**kwargs)
        except TypeError:
            continue
        except Exception as exc:
            print(f"VAE tiling（{desc}）开启失败：{exc}")
            continue
        try:  # 让流水线侧也走 tiling 分支
            vae._gaoang_tiling = True
        except Exception:
            pass
        print(f"已开启 VAE tiling（{desc}）")
        return True
    return False


def is_oom(exc):
    text = f"{type(exc).__name__} {exc}".lower().replace(" ", "")
    return "outofmemory" in text or "outofmemoryerror" in text


def generate(pipe, torch, item, args, render_size):
    generator = torch.Generator(device="cpu").manual_seed(item["seed"])
    out = pipe(
        prompt=item["prompt"],
        width=render_size[0],
        height=render_size[1],
        generator=generator,
        **call_kwargs(pipe, args),
    )
    return out.images[0]


# ---------------------------------------------------------------- 导出（2K → 交付尺寸）

def export_image(image, size):
    """2K 原图 → 交付尺寸：按目标比例中心微裁 → Lanczos 下采样 → 轻量锐化。

    下采样把噪声平均掉，锐化把缩图损失的边缘找回来。target 比例与原图差在 1% 以内，
    裁掉的是边缘几个到二十几个像素，不会切到目标。
    """
    from PIL import Image, ImageFilter

    if image.mode != "RGB":
        image = image.convert("RGB")  # VAE 是 RGBA，去掉 alpha 免得 PNG 带透明底

    if size is None:
        return image

    tw, th = size
    w, h = image.size
    if tw > w or th > h:
        print(f"  警告：导出尺寸 {tw}x{th} 大于渲染尺寸 {w}x{h}，会放大变糊，已跳过缩放")
        return image

    target_ratio = tw / th
    cur_ratio = w / h
    if abs(cur_ratio - target_ratio) > 1e-4:
        if cur_ratio > target_ratio:
            nw = int(round(h * target_ratio))
            left = (w - nw) // 2
            image = image.crop((left, 0, left + nw, h))
        else:
            nh = int(round(w / target_ratio))
            top = (h - nh) // 2
            image = image.crop((0, top, w, top + nh))

    image = image.resize((tw, th), Image.LANCZOS)
    return image.filter(ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=3))


# ---------------------------------------------------------------- 质检

def qc_metrics(path):
    """单图质量指标（相对值，用来横向比较批次，不能当绝对阈值）：

    sharp  ：拉普拉斯方差，越大越锐；同一场景下明显偏低说明糊。
    noise  ：高频能量占比，越大噪点越多。
    band_h / band_v：行均值 / 列均值频谱在 6~60 像素周期频段的局部突出度，
                     就是肉眼看到的横条 / 竖条：干净图 1~4，明显条纹 >50。
    """
    import numpy as np
    from PIL import Image

    gray = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
    inner = gray[1:-1, 1:-1]
    lap = np.abs(4 * inner - gray[:-2, 1:-1] - gray[2:, 1:-1] - gray[1:-1, :-2] - gray[1:-1, 2:])
    sharp = float(lap.var())
    noise = float(lap.mean() / (gray.mean() + 1e-6))

    def band(profile):
        """行 / 列均值去均值后做 FFT，在 6~60 像素周期的频段里找最突出的峰。

        峰高取"该频点幅度 / 左右各 4 个频点的中位数"，也就是局部突出度：
        低频的整体明暗渐变是平滑下降的尾巴，不会形成尖峰；周期性细纹才会。
        实测：干净图 1~4，有明显条纹 >50。
        """
        p = profile - profile.mean()
        spec = np.abs(np.fft.rfft(p))
        kmin = max(3, int(round(p.size / 60)))
        kmax = min(spec.size - 1, int(round(p.size / 6)))
        best = 0.0
        for k in range(kmin, kmax + 1):
            lo, hi = max(0, k - 4), min(spec.size, k + 5)
            neigh = np.concatenate([spec[lo:k], spec[k + 1:hi]])
            if neigh.size < 3:
                continue
            best = max(best, float(spec[k] / (np.median(neigh) + 1e-6)))
        return best

    return {
        "sharp": sharp,
        "noise": noise,
        "band_h": band(gray.mean(axis=1)),
        "band_v": band(gray.mean(axis=0)),
    }


def run_qc(meta_paths, root, sample):
    records = []
    for meta_path in meta_paths:
        records += [json.loads(line) for line in meta_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    records = [r for r in records if (root / r["image"]).exists()]
    if not records:
        print("没有可质检的图片")
        return
    if sample and len(records) > sample:
        step = len(records) / sample
        records = [records[int(i * step)] for i in range(sample)]

    rows = []
    for rec in records:
        try:
            rows.append((rec["id"], qc_metrics(root / rec["image"])))
        except Exception as exc:
            print(f'  [{rec["id"]}] 质检失败：{exc}')

    print(f"质检抽样 {len(rows)} 张")
    for key, name, hint in (("sharp", "锐度(拉普拉斯方差)", "偏低=糊"),
                            ("noise", "高频噪声占比", "偏高=噪点"),
                            ("band_h", "横向条带能量", "偏高=横条"),
                            ("band_v", "纵向条带能量", "偏高=竖条")):
        vals = sorted(r[1][key] for r in rows)
        med = vals[len(vals) // 2]
        print(f"  {name}: 中位 {med:.4f}，最小 {vals[0]:.4f}，最大 {vals[-1]:.4f}（{hint}）")

    print("  最可疑的 5 张（条带能量最高）：")
    for item_id, m in sorted(rows, key=lambda r: -(r[1]["band_h"] + r[1]["band_v"]))[:5]:
        print(f"    {item_id}  横条 {m['band_h']:.3f} 竖条 {m['band_v']:.3f} 锐度 {m['sharp']:.0f}")


# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser(description="Qwen-Image-2.1-Turbo 批量出图（diffusers）")
    ap.add_argument("--model", default=default_model())
    ap.add_argument("--out", default=default_out())
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--dtype", choices=["bf16", "fp16"], default="bf16",
                    help="保持 bf16；fp16 的 VAE 会溢出出条带")
    ap.add_argument("--size", default=DEFAULT_RENDER,
                    help=f"渲染尺寸：预设 {list(OFFICIAL_SIZES)} 或 WxH，默认 {DEFAULT_RENDER}（2752x1536）")
    ap.add_argument("--export", default=DEFAULT_EXPORT,
                    help=f"交付尺寸（Lanczos 下采样）：WxH，默认 {DEFAULT_EXPORT}；填 none 则原样交付 2K")
    ap.add_argument("--keep-source", action="store_true", help="额外保留 2K 原图到 <task>/_source/")
    ap.add_argument("--task", choices=SK.TASKS)
    ap.add_argument("--count", type=int, default=SK.PER_CLASS_DEFAULT, help="每类张数，默认 1500")
    ap.add_argument("--small", action="store_true", help="小批量预览：每类 20 张（写到 <OUT_DIR>_smoke）")
    ap.add_argument("--mini", action="store_true", help=f"小批量验收：每类 {MINI_PER_CLASS} 张（写到 <OUT_DIR>_mini）")
    ap.add_argument("--limit", type=int, default=0, help="只跑计划里的前 N 张（分片前）")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--seed-salt", type=int, default=0,
                    help="换批次种子；质检淘汰后补图时改这个值，避免重跑出同一张")
    ap.add_argument("--steps", type=int, default=None, help="默认用权重内置的 8 步调度，别乱改")
    ap.add_argument("--cfg", type=float, default=None, help="默认 1；调高才可能让负向提示词生效")
    ap.add_argument("--vae-tiling", action="store_true", help="显存不够时才开，接缝会变成网格条纹")
    ap.add_argument("--tile-size", type=int, default=None, help="VAE tiling 的 tile 边长，开 tiling 时建议 1024")
    ap.add_argument("--offload", action="store_true", help="显存吃紧时开，速度明显变慢")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--audit", nargs="+", metavar="META_JSONL")
    ap.add_argument("--qc", nargs="+", metavar="META_JSONL")
    ap.add_argument("--qc-sample", type=int, default=200)
    args = ap.parse_args()

    if args.audit:
        audit([Path(p) for p in args.audit])
        return
    if args.qc:
        paths = [Path(p) for p in args.qc]
        run_qc(paths, paths[0].parent, args.qc_sample)
        return

    render_size = parse_render(args.size)
    export_size = None if str(args.export).lower() in ("none", "") else parse_size(args.export)
    for name, value in (("渲染宽", render_size[0]), ("渲染高", render_size[1])):
        if value % 32 != 0:
            sys.exit(f"{name}={value} 不是 32 的倍数；VAE 16 倍下采样 + 2×2 patch，宽高须为 32 的倍数")

    per_class = MINI_PER_CLASS if args.mini else (20 if args.small else args.count)
    plan = build_plan(args.task, per_class, args.seed_salt)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [item for i, item in enumerate(plan) if i % args.num_shards == args.shard]

    out_root = Path(args.out).expanduser()
    # 小批量（每类 != 1500）的 id 与全量前若干个 id 提示词不同，写同一目录会让全量续跑
    # 按 id 跳过这些图，造成图文不对应。没显式指定 --out 时自动换到带后缀的目录。
    if per_class != SK.PER_CLASS_DEFAULT:
        base = Path(default_out()).expanduser()
        if out_root.resolve() == base.resolve():
            tag = "smoke" if args.small else ("mini" if args.mini else f"n{per_class}")
            out_root = base.parent / f"{base.name}_{tag}"
            print(f"小批量（每类 {per_class} 张）：输出改到 {out_root}")
    out_root.mkdir(parents=True, exist_ok=True)

    if args.dry_run:
        suffix = "_" + args.task if args.task else ""
        plan_csv = out_root / f"plan{suffix}.csv"
        fields = ["id", "task", "task_name", "scene_id", "lane", "skeleton", "attr", "count",
                  "camera", "cam_tag", "light", "pool", "night", "scale", "seed", "prompt"]
        with open(plan_csv, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for item in plan:
                writer.writerow({k: item[k] for k in fields})
        counts = {}
        for item in plan:
            counts[item["task"]] = counts.get(item["task"], 0) + 1
        print(f"计划 {len(plan)} 张：{counts}")
        print(f"渲染 {render_size[0]}x{render_size[1]} → 交付 "
              f"{f'{export_size[0]}x{export_size[1]}' if export_size else '原尺寸'}")
        report_plan(plan)
        print(f"\n已写出 {plan_csv}")
        print(f"\n示例（{plan[0]['id']}，{plan[0]['scene_id']}）：\n{plan[0]['prompt']}")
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

    pipe, torch = load_pipeline(args.model, args.device, args.dtype,
                                args.vae_tiling, args.tile_size, args.offload)

    ok = fail = 0
    tiling_on = bool(args.vae_tiling)
    started_all = time.time()
    for idx, item in enumerate(plan, 1):
        if item["id"] in done:
            continue
        dest_dir = out_root / item["task"]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f'{item["id"]}.png'
        if dest.exists():
            ok += 1
            continue

        t0 = time.time()
        try:
            try:
                image = generate(pipe, torch, item, args, render_size)
            except Exception as exc:
                # 卡上有别人占用时，2K 的 VAE 解码会要 5~6 GB 连续显存而 OOM。
                # 自动开 VAE tiling 后立刻重试同一张，不让整片全废。
                if not is_oom(exc) or tiling_on:
                    raise
                try:
                    torch.npu.empty_cache()
                except Exception:
                    pass
                print(f'  [{item["id"]}] 显存不足，开启 VAE tiling 后重试（接缝风险，质检时留意）', flush=True)
                tiling_on = enable_vae_tiling(pipe, args.tile_size or 1024)
                image = generate(pipe, torch, item, args, render_size)
            if args.keep_source:
                src_dir = dest_dir / "_source"
                src_dir.mkdir(parents=True, exist_ok=True)
                image.convert("RGB").save(src_dir / f'{item["id"]}.png')
            export_image(image, export_size).save(dest)
        except Exception as exc:
            fail += 1
            msg = f"{type(exc).__name__}: {exc}"
            with open(out_root / f"failed{suffix}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({**item, "error": msg}, ensure_ascii=False) + "\n")
            print(f'  [{item["id"]}] 失败：{msg}', flush=True)
            continue

        elapsed = round(time.time() - t0, 1)
        record = {
            "id": item["id"], "task": item["task"], "task_name": item["task_name"],
            "label": item["task_name"], "target": item["target"],
            "scene_id": item["scene_id"], "lane": item["lane"],
            "skeleton": item["skeleton"], "attr": item["attr"], "count": item["count"],
            "camera": item["camera"], "cam_tag": item["cam_tag"], "light": item["light"],
            "pool": item["pool"], "night": item["night"],
            "scale": item["scale"], "light_text": item["light_text"],
            "seed": item["seed"], "seed_salt": args.seed_salt, "prompt": item["prompt"],
            "render_width": render_size[0], "render_height": render_size[1],
            "width": export_size[0] if export_size else render_size[0],
            "height": export_size[1] if export_size else render_size[1],
            "steps": args.steps, "cfg": args.cfg if args.cfg is not None else 1,
            "vae_tiling": tiling_on,
            "model": "Qwen-Image-2.1-Turbo", "dtype": args.dtype, "device": args.device,
            "image": str(dest.relative_to(out_root)).replace("\\", "/"),
            "elapsed_s": elapsed, "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        with open(meta_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        ok += 1
        avg = (time.time() - started_all) / max(ok, 1)
        eta = avg * (len(plan) - idx)
        print(f'[{idx}/{len(plan)}] {item["id"]} {elapsed}s 平均{avg:.1f}s 预计剩余{eta / 60:.0f}min -> {dest.name}',
              flush=True)

    print(f"本轮结束：成功 {ok} 张，失败 {fail} 张。元数据 {meta_path}")


def audit(meta_paths):
    """按任务统计产出，检查文件是否存在、尺寸是否一致。"""
    records = []
    for meta_path in meta_paths:
        records += [json.loads(line) for line in meta_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    root = meta_paths[0].parent
    counts, missing, broken, sizes = {}, [], [], {}
    ids = {}
    try:
        from PIL import Image
    except ImportError:
        Image = None
    for rec in records:
        counts[rec["task"]] = counts.get(rec["task"], 0) + 1
        ids.setdefault(rec["id"], 0)
        ids[rec["id"]] += 1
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
        name = SK.TASK_NAMES.get(key, key)
        print(f"{key}｜{name}: {counts[key]}")
    dup = {k: v for k, v in ids.items() if v > 1}
    print(f"总记录 {len(records)} 张，缺文件 {len(missing)}，损坏 {len(broken)}，重复 id {len(dup)}")
    if missing:
        print("缺失示例：" + ", ".join(missing[:5]))
    if broken:
        print("损坏示例：" + ", ".join(broken[:5]))
    if sizes:
        print("尺寸分布：" + ", ".join(f"{w}x{h}:{n}" for (w, h), n in sorted(sizes.items())))


if __name__ == "__main__":
    main()
