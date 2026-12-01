#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Qwen-Image-2.1 Turbo 批量出图（ComfyUI API / 昇腾 NPU）

用法（先看计划，不连服务器）：
    python scripts/comfy_batch.py --dry-run

正式跑（ComfyUI 已在 8188 起来，工作流已按要求配置好并导出 API JSON）：
    python scripts/comfy_batch.py --api-json ~/gaoang/workflows/qwen_turbo_t2i_api.json \
        --server http://127.0.0.1:8188 --task A --out ~/gaoang/outputs/dataset_v1

八卡并行时每张卡一个脚本进程，用 --shard / --num-shards 分片。

设计约束（与 docs 中的结论一致）：
- 只用 bf16 权重，int8_convrot 是 CUDA 量化格式，昇腾跑不了；
- 尺寸写成字面量 2400×1792（16:9 用 2752×1536），删除 ResolutionSelector；
- batch_size 固定 1；steps/cfg/调度不动（Turbo 的 ManualSigmas 是固定的 8 步轨迹）；
- 提示词是正向单路：CFG=1 时负向提示词无效，排除项必须写进正向描述。
"""

import argparse
import csv
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

# ---------------------------------------------------------------- 组合变量

# 5 个机位：高度/俯角/路面走向各不相同，用来制造构图差异（换种子不会带来这个）。
# 按任务分开：任务 A 的目标是两轮车，飞太高只有十几个像素，检测训练没有价值，
# 所以 A 的机位压在 80~150m；任务 B 判据是锥桶/围挡/机械这些大目标，可以飞到 180m。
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
    """每个场景固定 10 张 = 5 机位 × 2 光照；同组内相邻场景轮换光照，保证 4 种天气都覆盖。"""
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


# ---------------------------------------------------------------- 工作流改写

def _is_link(value):
    return (isinstance(value, list) and len(value) == 2
            and isinstance(value[0], str) and isinstance(value[1], int))


def _class_types(wf):
    return sorted({n.get("class_type", "?") for n in wf.values()})


def _find_latent(wf):
    for nid, node in wf.items():
        ct = node.get("class_type", "")
        inputs = node.get("inputs", {})
        if "Latent" in ct and "width" in inputs and "height" in inputs:
            return nid
    return None


def _find_text_node(wf):
    """优先 Qwen 2.1 的编码节点；否则退回任意 TextEncode（其 prompt 可能是字面量或连线）。"""
    for nid, node in wf.items():
        if node.get("class_type") == "TextEncodeQwenImage21":
            return nid
    for nid, node in wf.items():
        if node.get("class_type", "").startswith("TextEncode"):
            return nid
    return None


def _set_widget_text(wf, node_id, key, value):
    """把画布上的字符串输入改成字面量；若它是连线，则追到上游节点改。"""
    inputs = wf[node_id].setdefault("inputs", {})
    cur = inputs.get(key)
    if _is_link(cur):
        src_id = cur[0]
        src_inputs = wf[src_id].setdefault("inputs", {})
        for src_key in ("text", "value", "string", "prompt", "positive_prompt"):
            if isinstance(src_inputs.get(src_key), str):
                src_inputs[src_key] = value
                return True
        return False
    if isinstance(cur, str) or cur is None:
        inputs[key] = value
        return True
    return False


def patch_workflow(base_wf, item, width, height, prefix, steps=None):
    wf = json.loads(json.dumps(base_wf))

    # 1) 删掉 ResolutionSelector，把宽高写成字面量（官方预设本身就是整数，不需要反解）
    selectors = {nid for nid, n in wf.items() if n.get("class_type") == "ResolutionSelector"}
    for nid, node in wf.items():
        if nid in selectors:
            continue
        for key in ("width", "height"):
            link = node.get("inputs", {}).get(key)
            if _is_link(link) and link[0] in selectors:
                node["inputs"][key] = width if key == "width" else height
    for nid in selectors:
        wf.pop(nid, None)

    latent_id = _find_latent(wf)
    if latent_id is None:
        raise RuntimeError("API JSON 里找不到带 width/height 的 Latent 节点，类名清单：" + ", ".join(_class_types(wf)))
    latent_inputs = wf[latent_id]["inputs"]
    latent_inputs["width"] = width
    latent_inputs["height"] = height
    if "batch_size" in latent_inputs:
        latent_inputs["batch_size"] = 1

    text_id = _find_text_node(wf)
    if text_id is None:
        raise RuntimeError("API JSON 里找不到 TextEncode 节点，类名清单：" + ", ".join(_class_types(wf)))
    if not _set_widget_text(wf, text_id, "prompt", item["prompt"]):
        raise RuntimeError("无法改写 TextEncode 节点的 prompt，请检查该节点的文字来源节点")
    # CFG=1 时负向分支被跳过，写空即可；排除项已写在正向描述里
    if isinstance(wf[text_id]["inputs"].get("negative_prompt"), str):
        wf[text_id]["inputs"]["negative_prompt"] = ""

    seeded = 0
    for node in wf.values():
        inputs = node.get("inputs", {})
        if "seed" in inputs and not _is_link(inputs["seed"]):
            inputs["seed"] = item["seed"]
            seeded += 1
            if steps is not None and isinstance(inputs.get("steps"), int):
                inputs["steps"] = steps
    if seeded == 0:
        raise RuntimeError("API JSON 里找不到可写的 seed 输入，类名清单：" + ", ".join(_class_types(wf)))

    for node in wf.values():
        if node.get("class_type", "").startswith("SaveImage"):
            node.setdefault("inputs", {})["filename_prefix"] = prefix

    return wf


# ---------------------------------------------------------------- ComfyUI HTTP

def _post_json(url, payload):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url, timeout=30):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def queue_prompt(server, wf):
    body = _post_json(server.rstrip("/") + "/prompt", {"prompt": wf, "client_id": str(uuid.uuid4())})
    if "prompt_id" not in body:
        raise RuntimeError("提交失败：" + json.dumps(body, ensure_ascii=False)[:1000])
    if body.get("node_errors"):
        raise RuntimeError("节点报错：" + json.dumps(body["node_errors"], ensure_ascii=False)[:1000])
    return body["prompt_id"]


def wait_history(server, prompt_id, timeout_s):
    deadline = time.time() + timeout_s
    url = server.rstrip("/") + "/history/" + prompt_id
    while time.time() < deadline:
        hist = _get_json(url)
        entry = hist.get(prompt_id)
        if entry:
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError("采样失败：" + json.dumps(status, ensure_ascii=False)[:800])
            if status.get("completed") or entry.get("outputs"):
                return entry
        time.sleep(2)
    raise TimeoutError(f"等待超时（{timeout_s}s），prompt_id={prompt_id}")


def download_image(server, image, dest):
    query = urllib.parse.urlencode({
        "filename": image["filename"],
        "subfolder": image.get("subfolder", ""),
        "type": image.get("type", "output"),
    })
    with urllib.request.urlopen(server.rstrip("/") + "/view?" + query, timeout=120) as resp:
        dest.write_bytes(resp.read())


# ---------------------------------------------------------------- 主流程

def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Qwen-Image-2.1 Turbo 批量出图")
    ap.add_argument("--api-json", help="ComfyUI 导出的 API 格式工作流 JSON")
    ap.add_argument("--scenes", default=str(here.parent / "prompts" / "scenes.csv"))
    ap.add_argument("--server", default="http://127.0.0.1:8188")
    ap.add_argument("--out", default=str(Path.home() / "gaoang" / "outputs" / "dataset_v1"))
    ap.add_argument("--task", choices=["A", "B"], help="只跑某一个任务")
    ap.add_argument("--width", type=int, default=2400)
    ap.add_argument("--height", type=int, default=1792)
    ap.add_argument("--steps", type=int, default=None, help="一般不要改，Turbo 固定 8 步")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 张，用于试跑")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=900, help="单张等待上限（秒）")
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true", help="只展开计划并写出 plan.csv")
    ap.add_argument("--audit", nargs="+", metavar="META_JSONL", help="统计已产出的图片与分组数量（可传多个分片文件）")
    args = ap.parse_args()

    if args.audit:
        audit([Path(p) for p in args.audit])
        return

    for name, value in (("width", args.width), ("height", args.height)):
        if value % 32 != 0:
            sys.exit(f"{name}={value} 不是 32 的倍数，Qwen 的 latent 是 16 倍下采样，官方预设也都是 32 的倍数")

    plan = build_plan(load_scenes(Path(args.scenes)), args.task)
    if args.limit:
        plan = plan[:args.limit]
    if args.num_shards > 1:
        plan = [item for i, item in enumerate(plan) if i % args.num_shards == args.shard]

    out_root = Path(args.out).expanduser()
    out_root.mkdir(parents=True, exist_ok=True)
    plan_csv = out_root / f"plan{'_' + args.task if args.task else ''}{'' if args.num_shards == 1 else f'_shard{args.shard}'}.csv"

    if args.dry_run:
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
        print(f"示例提示词（{plan[0]['id']}）：\n{plan[0]['prompt']}")
        return

    if not args.api_json:
        sys.exit("需要 --api-json：在 ComfyUI 里载入模板并改成 bf16 权重后，用「工作流 → 导出(API)」得到")

    base_wf = json.loads(Path(args.api_json).expanduser().read_text(encoding="utf-8"))
    if "nodes" in base_wf:
        sys.exit("这是画布格式（含 nodes 数组），请在 ComfyUI 里用「导出(API)」而不是保存")

    # 多进程并行时各分片写自己的元数据，跑完再 cat 合并，避免同时追加同一个文件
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
        print(f"续跑：已完成 {len(done)} 张，将跳过")

    failed_path = out_root / f"failed{suffix}.jsonl"
    ok = fail = 0

    for idx, item in enumerate(plan, 1):
        if item["id"] in done:
            continue
        dest_dir = out_root / item["task"] / item["group"]
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f'{item["id"]}_s{item["seed"]}.png'
        prefix = f'gen/{item["task"]}/{item["group"]}/{item["id"]}'

        if dest.exists():
            ok += 1
            continue

        wf = patch_workflow(base_wf, item, args.width, args.height, prefix, args.steps)
        started = time.time()
        image = None
        last_error = ""
        for attempt in range(1, args.retries + 1):
            try:
                prompt_id = queue_prompt(args.server, wf)
                entry = wait_history(args.server, prompt_id, args.timeout)
                images = [img for out in entry.get("outputs", {}).values() for img in out.get("images", [])]
                if not images:
                    raise RuntimeError("任务完成但没有产出图片")
                image = images[0]
                break
            except Exception as exc:  # 网络抖动、OOM、超时都按次数重试
                last_error = f"{type(exc).__name__}: {exc}"
                print(f'  [{item["id"]}] 第 {attempt} 次失败：{last_error}', flush=True)
                time.sleep(5 * attempt)

        if image is None:
            fail += 1
            with open(failed_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({**item, "error": last_error}, ensure_ascii=False) + "\n")
            continue

        download_image(args.server, image, dest)
        record = {
            "id": item["id"], "task": item["task"], "group": item["group"],
            "label": item["label"], "is_violation": item["is_violation"],
            "scene_id": item["scene_id"], "note": item["note"], "pool": item["pool"],
            "camera": item["camera"], "light": item["light"], "seed": item["seed"],
            "prompt": item["prompt"], "width": args.width, "height": args.height,
            "steps": args.steps if args.steps is not None else 8, "cfg": 1, "model": "qwen_image_2.1_turbo_bf16",
            "server": args.server, "image": str(dest.relative_to(out_root)).replace("\\", "/"),
            "elapsed_s": round(time.time() - started, 1),
            "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        with open(meta_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        ok += 1
        print(f'[{idx}/{len(plan)}] {item["id"]} 完成 {record["elapsed_s"]}s -> {dest.name}', flush=True)

    print(f"本轮结束：成功 {ok} 张，失败 {fail} 张。元数据在 {meta_path}")


def audit(meta_paths):
    """按分组统计产出，检查文件是否存在、尺寸是否一致。"""
    records = []
    for meta_path in meta_paths:
        records += [json.loads(line) for line in meta_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    root = meta_paths[0].parent
    counts = {}
    missing = []
    broken = []
    sizes = {}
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
    print(f"总记录 {len(records)} 张，缺文件 {len(missing)} 张，损坏 {len(broken)} 张")
    if missing:
        print("缺失示例：" + ", ".join(missing[:5]))
    if broken:
        print("损坏示例：" + ", ".join(broken[:5]))
    if sizes:
        print("尺寸分布：" + ", ".join(f"{w}x{h}:{n}" for (w, h), n in sorted(sizes.items())))


if __name__ == "__main__":
    main()
