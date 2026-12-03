#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""data_v3 批量出图（Qwen-Image-2.1-Turbo，diffusers + torch_npu）

提示词数据在 prompts/prompt_data_v3.py，设计依据《提示词设计.md》(v5)。
与旧版本完全隔离：默认输出 data_v3/（--small 写 data_v3_small/），**不写任何元数据**，
断点续跑只看目标 PNG 是否已存在。

用法：
    python scripts/gen_v3.py --dry-run               # 只看计划、配比与示例提示词（不加载模型）
    python scripts/gen_v3.py --small                 # 小批量：每类 100 张 → data_v3_small/
    python scripts/gen_v3.py                         # 全量：每类 1400 张 → data_v3/
    python scripts/gen_v3.py --task A                # 只跑一类
    python scripts/gen_v3.py --seed-salt 2           # 质检淘汰后换种子补图

多卡（推荐用 supervisor，动态挑卡、卡不够自动换卡、已出 PNG 自动跳过）：
    N=3 bash scripts/run_v3.sh              # 全量，3 张卡
    N=3 bash scripts/run_v3.sh --small      # 小批量，3 张卡

手动分片（每张卡一个进程，--small 同样适用）：
    ASCEND_RT_VISIBLE_DEVICES=4 python scripts/gen_v3.py --num-shards 2 --shard 0
    ASCEND_RT_VISIBLE_DEVICES=5 python scripts/gen_v3.py --num-shards 2 --shard 1

--dynamic 队列认领模式（run_v3.sh 内部使用，也可手动多开）：
    遍历完整计划，每张图三态：.png 已存在 → 跳过；.lck 存在 → 他人在跑 → 跳过；
    否则原子抢锁 → 生成 → 临时文件 rename 成 PNG → 删锁。失败写 .fail 标记；
    连续 OOM 超过 --max-oom 次以退出码 42 退出，让 supervisor 换一张显存充裕的卡。

为什么不在 1K 直接出图：Turbo 的 8 步 sigma 表按官方 2K（约 4.2 MP）烘焙蒸馏，
1K 档属分布外推理，会糊、噪点、条带。本脚本始终 2752x1536 采样，
再中心微裁 + Lanczos 下采样到 1920x1080 + 轻锐化交付；全程 bf16（含 VAE），
VAE 解码 OOM 时自动开 tiling（tile 1024）并重试同一张；不传 steps / cfg。
"""

import argparse
import hashlib
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from env_local import data_root, default_model, load_env_local  # noqa: E402
from prompts import prompt_data_v3 as PD  # noqa: E402

load_env_local()

RENDER_SIZE = (2752, 1536)   # 官方 2K 16:9 预设
EXPORT_SIZE = (1920, 1080)   # 交付尺寸


# ---------------------------------------------------------------- 计划展开

def _seed_of(*parts):
    raw = "|".join(str(p) for p in parts).encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:12], 16)


def _hash01(text):
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:12], 16) / 16**12


def weighted_pick(combos, n):
    """确定性加权无放回抽样（A-Res）：key = u^(1/w)，u 由提示词哈希得到。

    保证取出的提示词互不重复，属性权重按比例体现；同一数据文件永远选出同一批。
    """
    if n >= len(combos):
        return list(combos)
    return sorted(combos, key=lambda c: -_hash01(c["prompt"]) ** (1.0 / c["w"]))[:n]


def split_by_weight(weights, total):
    """按权重把 total 张分到各槽（最大余数法，权重 >0 的槽至少 1 张，合计恰为 total）。"""
    n = len(weights)
    if total <= 0:
        return [0] * n
    if total < n:
        out = [0] * n
        for i in sorted(range(n), key=lambda i: -weights[i])[:total]:
            out[i] = 1
        return out
    base = [1 if w > 0 else 0 for w in weights]
    rest = total - sum(base)
    scale = sum(weights)
    raw = [rest * w / scale for w in weights]
    for i, value in enumerate(raw):
        base[i] += int(value)
    left = total - sum(base)
    order = sorted(range(n), key=lambda i: base[i] - (1 + raw[i]))
    for i in order[:left]:
        base[i] += 1
    return base


def build_prompt(cam, body, scale, light):
    """固定顺序：机位 → 骨架 → 尺度 → 光照 → 成像质量 → 风格。"""
    return "，".join([cam, body, scale, light, PD.IMAGING, PD.STYLE])


def build_plan(task=None, per_class=PD.PER_CLASS_FULL, salt=0):
    """骨架按权重配额 → 骨架内数量按权重配额 → 单元内确定性加权抽样。种子可复现。"""
    plan = []
    for tname in PD.TASKS:
        if task and tname != task:
            continue
        quotas = split_by_weight(PD.SKELETON_WEIGHTS[tname], per_class)
        seq = 0
        for si, quota in enumerate(quotas):
            if quota <= 0:
                continue
            skel = PD.SKELETONS[tname][si]
            cquotas = split_by_weight(PD.COUNT_WEIGHTS[tname], quota)
            for ci, cnt in enumerate(PD.COUNTS[tname]):
                if cquotas[ci] <= 0:
                    continue
                combos = []
                for attr, w in PD.attr_weight_items(tname):
                    for sv in range(PD.sep_variants(tname, cnt)):
                        body = skel.replace("{tgt}", PD.render_target(tname, attr, cnt, sv))
                        for ki, cam in enumerate(PD.CAMERAS):
                            for li, light in enumerate(PD.LIGHTS):
                                prompt = build_prompt(cam, body, PD.SCALES[tname][ki], light)
                                combos.append({
                                    "task": tname, "count": cnt, "ci": ki, "w": w,
                                    "cam": PD.CAMERA_TAGS[ki], "lane": PD.LANE_TAGS[tname][si],
                                    "prompt": prompt,
                                    "seed": _seed_of(prompt, salt),
                                })
                if cquotas[ci] > len(combos):
                    sys.exit(f"{tname}-{si + 1:02d}×{cnt}目标 组合数 {len(combos)} 不足配额 {cquotas[ci]}")
                for item in weighted_pick(combos, cquotas[ci]):
                    seq += 1
                    item["id"] = f"{tname}_{seq:04d}"
                    plan.append(item)
    return plan


def report(plan):
    """打印每个任务的张数、唯一提示词数与机位 / 位置 / 数量分布。"""
    for tname in PD.TASKS:
        items = [p for p in plan if p["task"] == tname]
        if not items:
            continue
        print(f"\n== {tname}｜{PD.TASK_NAMES[tname]}：{len(items)} 张，"
              f"唯一提示词 {len({p['prompt'] for p in items})} 条")
        grp = [0, 0, 0]
        for p in items:
            grp[0 if p["ci"] < 4 else (1 if p["ci"] < 8 else 2)] += 1
        print(f"   机位：正俯视 {grp[0] / len(items):.0%}，斜俯视 {grp[1] / len(items):.0%}，"
              f"远距离 {grp[2] / len(items):.0%}")
        lanes = {}
        for p in items:
            lanes[p["lane"]] = lanes.get(p["lane"], 0) + 1
        print("   位置：" + "，".join(f"{k} {v / len(items):.0%}"
                                     for k, v in sorted(lanes.items(), key=lambda kv: -kv[1])))
        cnts = {}
        for p in items:
            cnts[p["count"]] = cnts.get(p["count"], 0) + 1
        print("   目标数：" + "，".join(f"{k}个 {v / len(items):.0%}" for k, v in sorted(cnts.items())))


# ---------------------------------------------------------------- 模型

def enable_vae_tiling(pipe, tile_size=1024):
    """AutoencoderKL 收 tile_sample_min_size，AutoencoderKLQwenImage21 不收参数，依次尝试。"""
    vae = getattr(pipe, "vae", None)
    if vae is None:
        return False
    for kwargs in ({"tile_sample_min_size": tile_size}, {}):
        try:
            vae.enable_tiling(**kwargs)
        except TypeError:
            continue
        except Exception as exc:
            print(f"VAE tiling 开启失败：{exc}")
            continue
        return True
    return False


def load_pipeline(model, device, vae_tiling, tile_size):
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
        enable_vae_tiling(pipe, tile_size)
    return pipe, torch


def is_oom(exc):
    """宽松匹配：昇腾 OOM 常见 'Out of memory' / 'HBM has not enough space' / 'failed to alloc'。

    误判的代价只是开 tiling 重试一次；漏判的代价是绕过换卡逻辑、整批失败。
    """
    text = f"{type(exc).__name__} {exc}".lower()
    return ("outofmemory" in text.replace(" ", "")
            or "out of memory" in text
            or ("hbm" in text and "not enough" in text)
            or "failed to alloc" in text)


def call_kwargs(pipe):
    """pipeline 支持就打开 KV cache（省文本编码时间）；不传 steps / cfg。"""
    import inspect
    if "use_kv_cache" in inspect.signature(pipe.__call__).parameters:
        return {"use_kv_cache": True}
    return {}


def generate(pipe, torch, item, extra):
    """不传 steps / cfg：保持权重烘焙的 8 步调度与 CFG=1。"""
    gen = torch.Generator(device="cpu").manual_seed(item["seed"])
    return pipe(prompt=item["prompt"], width=RENDER_SIZE[0], height=RENDER_SIZE[1],
                generator=gen, **extra).images[0]


def probe_free_hbm_gb():
    """**加载权重之前**的空闲显存（GB）；无 NPU 或读不到返回 None。

    时点是关键：加载后我们自己的权重占约 30GB，干净卡也只剩约 21GB，
    按加载后的数判"显存不足"会永远误触发 tiling。加载前干净卡空闲约 51.6GB，
    阈值取 46GB：只有卡上确实有别人的任务（已用 >5.6GB）才降级 tiling。
    """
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


# ---------------------------------------------------------------- 导出（2K → 1080p）

def export_image(image):
    """中心微裁到 16:9 → Lanczos 下采样 → 轻量锐化；强制 RGB（VAE 是 RGBA）。"""
    from PIL import Image, ImageFilter

    if image.mode != "RGB":
        image = image.convert("RGB")
    w, h = image.size
    tw, th = EXPORT_SIZE
    nw = int(round(h * tw / th))  # 2752x1536 → 裁到 2731x1536，去掉 21px
    if 0 < nw < w:
        left = (w - nw) // 2
        image = image.crop((left, 0, left + nw, h))
    return image.resize(EXPORT_SIZE, Image.LANCZOS).filter(
        ImageFilter.UnsharpMask(radius=1.0, percent=60, threshold=3))


# ---------------------------------------------------------------- 主流程

def guard_out_dir(path):
    """dataset_v3 是上一版提示词跑出来的成品目录，已有数据，禁止本脚本写入。

    两道判据：目录名以 dataset_ 开头；或目录里有旧链路的 metadata_shard*.jsonl。
    """
    if path.name.startswith("dataset_"):
        sys.exit(f"拒绝写入 {path}：dataset_* 是旧版提示词的数据集，本脚本只写 data_v3*。"
                 f"去掉 --out 用默认目录，或换一个 data_v3 开头的目录名。")
    if path.is_dir() and any(path.glob("metadata_shard*.jsonl")):
        sys.exit(f"拒绝写入 {path}：目录里有旧版 metadata_shard*.jsonl，属于上一版数据集。"
                 f"去掉 --out 用默认目录，或换一个 data_v3 开头的目录名。")


def main():
    ap = argparse.ArgumentParser(description="data_v3 批量出图（Qwen-Image-2.1-Turbo）")
    ap.add_argument("--model", default=default_model())
    ap.add_argument("--out", default=None,
                    help="默认 /data_1/shixi/shixi_gaoang/outputs/data_v3（可用 DATA_ROOT 环境变量改根目录）；"
                         "--small 自动用 data_v3_small，--count 非 1400 自动用 data_v3_nN"
                         "（不读 OUT_DIR 环境变量，避免与旧版本混写）")
    ap.add_argument("--device", default="npu:0")
    ap.add_argument("--task", choices=PD.TASKS)
    ap.add_argument("--count", type=int, default=PD.PER_CLASS_FULL, help="每类张数，默认 1400")
    ap.add_argument("--small", action="store_true",
                    help=f"小批量验证：每类 {PD.PER_CLASS_SMALL} 张 → data_v3_small/")
    ap.add_argument("--limit", type=int, default=0, help="只跑计划里的前 N 张（调试用）")
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--seed-salt", type=int, default=0, help="质检淘汰补图时换种子")
    ap.add_argument("--vae-tiling", action="store_true", help="显存不够时才开，接缝会变网格条纹")
    ap.add_argument("--tile-size", type=int, default=1024)
    ap.add_argument("--dynamic", action="store_true",
                    help="队列认领模式：多进程共享同一计划，.png 跳过、.lck 认领、.fail 标记失败")
    ap.add_argument("--max-oom", type=int, default=3,
                    help="--dynamic 下连续 OOM 超过此次数以退出码 42 退出（让 supervisor 换卡）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    per_class = PD.PER_CLASS_SMALL if args.small else args.count
    plan = build_plan(args.task, per_class, args.seed_salt)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [p for i, p in enumerate(plan) if i % args.num_shards == args.shard]

    if args.out:
        out_root = Path(args.out).expanduser()
    else:
        out_root = Path(data_root()) / "outputs" / "data_v3"
        if args.small:
            out_root = out_root.with_name("data_v3_small")
        elif per_class != PD.PER_CLASS_FULL:
            out_root = out_root.with_name(f"data_v3_n{per_class}")
    guard_out_dir(out_root)

    if args.dry_run:
        report(plan)
        for t in PD.TASKS:
            items = [p for p in plan if p["task"] == t]
            if items:
                print(f"\n示例（{items[0]['id']}，{items[0]['cam']}，{items[0]['lane']}）：")
                print(items[0]["prompt"])
        print(f"\n计划合计 {len(plan)} 张")  # run_v3.sh 解析
        print(f"EXPECTED={len(plan)}")
        print(f"OUT_DIR={out_root}")
        return

    if not Path(args.model).expanduser().is_dir():
        sys.exit(f"模型目录不存在：{args.model}（需要 diffusers 目录格式）")
    out_root.mkdir(parents=True, exist_ok=True)

    # 预检空闲显存（必须在加载前测，见 probe_free_hbm_gb 注释）：
    # 干净卡直出（无接缝）；卡上确实有别人的任务才预开 tiling。
    pre_tiling = bool(args.vae_tiling)
    if not pre_tiling:
        free_gb = probe_free_hbm_gb()
        if free_gb is not None and free_gb < 46:
            pre_tiling = True
            print(f"加载前空闲显存 {free_gb:.0f}GB < 46GB，预开 VAE tiling（质检留意网格接缝）", flush=True)

    pipe, torch = load_pipeline(args.model, args.device, pre_tiling, args.tile_size)
    extra = call_kwargs(pipe)
    tiling_on = pre_tiling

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
                image = generate(pipe, torch, item, extra)
            except Exception as exc:
                # 卡上有别人占用时 2K 的 VAE 解码会 OOM：开 tiling 后立刻重试同一张
                if not is_oom(exc) or tiling_on:
                    raise
                try:
                    torch.npu.empty_cache()
                except Exception:
                    pass
                print(f'  [{item["id"]}] 显存不足，开启 VAE tiling 后重试（质检留意网格接缝）', flush=True)
                tiling_on = enable_vae_tiling(pipe, args.tile_size)
                image = generate(pipe, torch, item, extra)
            export_image(image).save(tmp, format="PNG")  # 扩展名不是 .png，必须显式指定格式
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
              f'平均{avg:.1f}s 预计剩余{eta / 60:.0f}min', flush=True)

    print(f"结束：成功 {ok} 张，跳过已存在 {skip} 张，失败 {fail} 张 → {out_root}")


if __name__ == "__main__":
    main()
