#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为出图目录生成浏览器可看的相册页（index.html + 缩略图）。

用法：
    python scripts/make_gallery.py /data_1/shixi/shixi_gaoang/outputs/dataset_v1
    python scripts/make_gallery.py <目录> --max-side 640 --no-thumbs

然后在服务器上起静态服务（配合 SecureCRT 本地端口转发）：
    cd /data_1/shixi/shixi_gaoang/outputs/dataset_v1 && python -m http.server 8765 --bind 127.0.0.1

本地浏览器：http://127.0.0.1:8765/
点击缩略图看原图，便于人工抽检与淘汰。
"""

import argparse
from pathlib import Path

from PIL import Image

GROUPS = [("A", "pos", "任务 A · 正样本"), ("A", "hardneg", "任务 A · 难负"),
          ("A", "neg", "任务 A · 普通负"), ("B", "pos", "任务 B · 正样本"),
          ("B", "hardneg", "任务 B · 难负"), ("B", "neg", "任务 B · 普通负")]

HTML_HEAD = """<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8">
<title>出图质检</title>
<style>
 body{margin:0;padding:20px;background:#111;color:#ddd;font:14px/1.5 system-ui,sans-serif}
 h1{font-size:18px;font-weight:600;margin:0 0 8px}
 h2{font-size:15px;font-weight:500;margin:28px 0 10px;color:#9ad}
 .meta{color:#888;font-size:12px;margin-bottom:16px}
 .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}
 figure{margin:0;background:#1c1c1c;border:1px solid #2a2a2a;border-radius:8px;overflow:hidden}
 img{display:block;width:100%;height:auto;background:#000}
 figcaption{padding:6px 8px;font-size:11px;color:#9a9a9a;word-break:break-all}
 a{color:inherit;text-decoration:none}
</style></head><body>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--max-side", type=int, default=560)
    ap.add_argument("--no-thumbs", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"目录不存在：{root}")

    thumb_dir = root / "_thumbs"
    items = {(task, group): [] for task, group, _label in GROUPS}
    for task, group, _label in GROUPS:
        folder = root / task / group
        if folder.is_dir():
            items[(task, group)] = sorted(folder.glob("*.png"))

    total = sum(len(v) for v in items.values())
    parts = [HTML_HEAD, f"<h1>出图质检 · {root.name}</h1>",
             f'<div class="meta">共 {total} 张 · 点击缩略图看原图</div>']

    for key in GROUPS:
        task, group, label = key
        files = items[(task, group)]
        if not files:
            continue
        parts.append(f"<h2>{label}（{len(files)}）</h2><div class='grid'>")
        for path in files:
            rel = path.relative_to(root).as_posix()
            if args.no_thumbs:
                src = rel
            else:
                thumb_dir.mkdir(exist_ok=True)
                thumb = thumb_dir / (path.stem + ".jpg")
                if not thumb.exists() or thumb.stat().st_mtime < path.stat().st_mtime:
                    with Image.open(path) as im:
                        im = im.convert("RGB")
                        im.thumbnail((args.max_side, args.max_side))
                        im.save(thumb, format="JPEG", quality=82)
                src = thumb.relative_to(root).as_posix()
            parts.append(f"<figure><a href='{rel}' target='_blank'>"
                         f"<img loading='lazy' src='{src}'></a>"
                         f"<figcaption>{path.name}</figcaption></figure>")
        parts.append("</div>")

    parts.append("</body></html>")
    out = root / "index.html"
    out.write_text("\n".join(parts), encoding="utf-8")
    print(f"已生成 {out}（{total} 张）")
    print(f"起服务：cd {root} && python -m http.server 8765 --bind 127.0.0.1")


if __name__ == "__main__":
    main()
